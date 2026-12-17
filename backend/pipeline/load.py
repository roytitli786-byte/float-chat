from datetime import datetime
from pathlib import Path

import gsw
import pyarrow.parquet as pq
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.sessions import SessionLocal


def profile_id(wmo_id: int, cycle_number: int, profile_date: datetime) -> str:
    timestamp = profile_date.strftime("%Y-%m-%dT%H:%M:%S")
    return f"{wmo_id}_{cycle_number}_{timestamp}"


def _depth_m(pressure_dbar: float, latitude: float) -> float:
    return abs(float(gsw.z_from_p(pressure_dbar, latitude)))


def _upsert_float(session: Session, wmo_id: int, profile_date: datetime) -> None:
    session.execute(
        text(
            """
            INSERT INTO argo_floats (wmo_id, last_seen_at)
            VALUES (:wmo_id, :profile_date)
            ON CONFLICT (wmo_id) DO UPDATE SET
                last_seen_at = COALESCE(
                    GREATEST(argo_floats.last_seen_at, EXCLUDED.last_seen_at),
                    EXCLUDED.last_seen_at
                )
            """
        ),
        {"wmo_id": wmo_id, "profile_date": profile_date},
    )


def _upsert_profile(session: Session, row: dict, pid: str) -> None:
    point_wkt = f"SRID=4326;POINT({row['longitude']} {row['latitude']})"
    session.execute(
        text(
            """
            INSERT INTO argo_profiles (
                profile_id, wmo_id, cycle_number, profile_timestamp,
                latitude, longitude, location, data_mode
            )
            VALUES (
                :profile_id, :wmo_id, :cycle_number, :profile_date,
                :latitude, :longitude, ST_GeogFromText(:point_wkt), :data_mode
            )
            ON CONFLICT (profile_id) DO UPDATE SET
                wmo_id = EXCLUDED.wmo_id,
                cycle_number = EXCLUDED.cycle_number,
                profile_timestamp = EXCLUDED.profile_timestamp,
                latitude = EXCLUDED.latitude,
                longitude = EXCLUDED.longitude,
                location = EXCLUDED.location,
                data_mode = EXCLUDED.data_mode,
                ingested_at = NOW()
            """
        ),
        {
            "profile_id": pid,
            "wmo_id": row["wmo_id"],
            "cycle_number": row["cycle_number"],
            "profile_date": row["profile_date"],
            "latitude": row["latitude"],
            "longitude": row["longitude"],
            "point_wkt": point_wkt,
            "data_mode": row["data_mode"],
        },
    )


def _upsert_measurement(session: Session, row: dict, pid: str) -> None:
    session.execute(
        text(
            """
            INSERT INTO argo_measurements (
                profile_id, level_idx, pressure_dbar, pres_qc, depth_m,
                temp_c, temp_qc, psal_psu, psal_qc
            )
            VALUES (
                :profile_id, :level_idx, :pressure_dbar, :pres_qc, :depth_m,
                :temp_c, :temp_qc, :psal_psu, :psal_qc
            )
            ON CONFLICT (profile_id, level_idx) DO UPDATE SET
                pressure_dbar = EXCLUDED.pressure_dbar,
                pres_qc = EXCLUDED.pres_qc,
                depth_m = EXCLUDED.depth_m,
                temp_c = EXCLUDED.temp_c,
                temp_qc = EXCLUDED.temp_qc,
                psal_psu = EXCLUDED.psal_psu,
                psal_qc = EXCLUDED.psal_qc
            """
        ),
        {
            "profile_id": pid,
            "level_idx": row["level_idx"],
            "pressure_dbar": row["pressure_dbar"],
            "pres_qc": row["pres_qc"],
            "depth_m": _depth_m(row["pressure_dbar"], row["latitude"]),
            "temp_c": row["temp_c"],
            "temp_qc": row["temp_qc"],
            "psal_psu": row["psal_psu"],
            "psal_qc": row["psal_qc"],
        },
    )


def load_parquet_files(
    profiles_path: Path,
    measurements_path: Path,
    session: Session | None = None,
) -> dict[str, int]:
    """Load transformed profiles and measurements through the existing DB session."""
    profiles = pq.read_table(profiles_path).to_pylist()
    measurements = pq.read_table(measurements_path).to_pylist()

    owns_session = session is None
    db = session or SessionLocal()
    try:
        profile_ids: set[str] = set()
        for row in profiles:
            pid = profile_id(row["wmo_id"], row["cycle_number"], row["profile_date"])
            profile_ids.add(pid)
            _upsert_float(db, row["wmo_id"], row["profile_date"])
            _upsert_profile(db, row, pid)

        for row in measurements:
            pid = profile_id(row["wmo_id"], row["cycle_number"], row["profile_date"])
            if pid not in profile_ids:
                raise ValueError(f"Measurement has no profile metadata: {pid}")
            _upsert_measurement(db, row, pid)

        db.commit()
        return {
            "profiles_upserted": len(profiles),
            "measurements_upserted": len(measurements),
        }
    except SQLAlchemyError:
        db.rollback()
        raise
    finally:
        if owns_session:
            db.close()
