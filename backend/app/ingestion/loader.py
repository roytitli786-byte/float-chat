from datetime import datetime, timezone
import numpy as np
from sqlalchemy import text, func
from sqlalchemy.orm import Session
from app.db.models import ArgoFloat, ArgoProfile, ArgoMeasurement


def get_latest_profile_timestamp(db: Session) -> datetime | None:
    return db.query(func.max(ArgoProfile.profile_timestamp)).scalar()


def upsert_argo_records(db: Session, records: list[dict]) -> dict:
    if not records:
        return {"profiles_upserted": 0, "measurements_upserted": 0}

    profiles_seen: set[str] = set()
    level_counters: dict[str, int] = {}
    profiles_count = 0
    measurements_count = 0

    for row in records:
        wmo_id = row["wmo_id"]
        profile_id = row["profile_id"]
        ts = row["profile_timestamp"]
        if isinstance(ts, np.datetime64):
            ts = datetime.fromtimestamp(ts.astype("datetime64[s]").astype(int), tz=timezone.utc)

        if profile_id not in profiles_seen:
            float_obj = db.get(ArgoFloat, wmo_id)
            if not float_obj:
                db.add(ArgoFloat(wmo_id=wmo_id, last_seen_at=ts))
            elif float_obj.last_seen_at is None or ts > float_obj.last_seen_at:
                float_obj.last_seen_at = ts

            point_wkt = f"SRID=4326;POINT({row['longitude']} {row['latitude']})"
            db.execute(
                text("""
                    INSERT INTO argo_profiles (
                        profile_id, wmo_id, cycle_number, profile_timestamp,
                        latitude, longitude, location, data_mode
                    )
                    VALUES (
                        :profile_id, :wmo_id, :cycle_number, :profile_timestamp,
                        :latitude, :longitude, ST_GeogFromText(:point_wkt), 'R'
                    )
                    ON CONFLICT (profile_id) DO UPDATE SET
                        profile_timestamp = EXCLUDED.profile_timestamp,
                        latitude = EXCLUDED.latitude,
                        longitude = EXCLUDED.longitude,
                        location = EXCLUDED.location,
                        ingested_at = NOW()
                """),
                {
                    "profile_id": profile_id,
                    "wmo_id": wmo_id,
                    "cycle_number": row["cycle_number"],
                    "profile_timestamp": ts,
                    "latitude": row["latitude"],
                    "longitude": row["longitude"],
                    "point_wkt": point_wkt,
                },
            )
            profiles_seen.add(profile_id)
            profiles_count += 1

        lvl = level_counters.get(profile_id, 0)
        level_counters[profile_id] = lvl + 1

        db.execute(
            text("""
                INSERT INTO argo_measurements (
                    profile_id, level_idx, pressure_dbar, pres_qc, depth_m,
                    temp_c, temp_qc, psal_psu, psal_qc, doxy, doxy_qc,
                    cons_temp_c, abs_sal_gkg, sigma0_kgm3
                )
                VALUES (
                    :profile_id, :level_idx, :pressure_dbar, :pres_qc, :depth_m,
                    :temp_c, :temp_qc, :psal_psu, :psal_qc, :doxy, :doxy_qc,
                    :cons_temp_c, :abs_sal_gkg, :sigma0_kgm3
                )
                ON CONFLICT (profile_id, level_idx) DO UPDATE SET
                    pressure_dbar = EXCLUDED.pressure_dbar,
                    pres_qc = EXCLUDED.pres_qc,
                    depth_m = EXCLUDED.depth_m,
                    temp_c = EXCLUDED.temp_c,
                    temp_qc = EXCLUDED.temp_qc,
                    psal_psu = EXCLUDED.psal_psu,
                    psal_qc = EXCLUDED.psal_qc,
                    doxy = EXCLUDED.doxy,
                    doxy_qc = EXCLUDED.doxy_qc,
                    cons_temp_c = EXCLUDED.cons_temp_c,
                    abs_sal_gkg = EXCLUDED.abs_sal_gkg,
                    sigma0_kgm3 = EXCLUDED.sigma0_kgm3
            """),
            {
                "profile_id": profile_id,
                "level_idx": lvl,
                "pressure_dbar": row["pressure_dbar"],
                "pres_qc": row["pres_qc"],
                "depth_m": row["depth_m"],
                "temp_c": row["temp_c"],
                "temp_qc": row["temp_qc"],
                "psal_psu": row["psal_psu"],
                "psal_qc": row["psal_qc"],
                "doxy": row["doxy"],
                "doxy_qc": row["doxy_qc"],
                "cons_temp_c": row["cons_temp_c"],
                "abs_sal_gkg": row["abs_sal_gkg"],
                "sigma0_kgm3": row["sigma0_kgm3"],
            },
        )
        measurements_count += 1

    db.commit()
    return {"profiles_upserted": profiles_count, "measurements_upserted": measurements_count}