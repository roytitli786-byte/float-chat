from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from pipeline.parse import ParseResult, ParsedProfile


MEASUREMENTS_SCHEMA = pa.schema(
    [
        pa.field("wmo_id", pa.int64(), nullable=False),
        pa.field("cycle_number", pa.int64(), nullable=False),
        pa.field("profile_date", pa.timestamp("us", tz="UTC"), nullable=False),
        pa.field("latitude", pa.float64(), nullable=False),
        pa.field("longitude", pa.float64(), nullable=False),
        pa.field("data_mode", pa.string(), nullable=False),
        pa.field("level_idx", pa.int64(), nullable=False),
        pa.field("pressure_dbar", pa.float64(), nullable=False),
        pa.field("pres_qc", pa.int64(), nullable=False),
        pa.field("temp_c", pa.float64(), nullable=False),
        pa.field("temp_qc", pa.int64(), nullable=False),
        pa.field("psal_psu", pa.float64(), nullable=False),
        pa.field("psal_qc", pa.int64(), nullable=False),
        pa.field("source_file", pa.string(), nullable=False),
    ]
)

PROFILES_SCHEMA = pa.schema(
    [
        pa.field("wmo_id", pa.int64(), nullable=False),
        pa.field("cycle_number", pa.int64(), nullable=False),
        pa.field("profile_date", pa.timestamp("us", tz="UTC"), nullable=False),
        pa.field("latitude", pa.float64(), nullable=False),
        pa.field("longitude", pa.float64(), nullable=False),
        pa.field("data_mode", pa.string(), nullable=False),
        pa.field("source_file", pa.string(), nullable=False),
        pa.field("level_count", pa.int64(), nullable=False),
    ]
)


def _profile_rows(profile: ParsedProfile, source_file: str) -> tuple[dict, list[dict]]:
    profile_row = {
        "wmo_id": profile.wmo_id,
        "cycle_number": profile.cycle_number,
        "profile_date": profile.profile_date,
        "latitude": profile.latitude,
        "longitude": profile.longitude,
        "data_mode": profile.data_mode,
        "source_file": source_file,
        "level_count": len(profile.levels),
    }

    measurement_rows = [
        {
            "wmo_id": profile.wmo_id,
            "cycle_number": profile.cycle_number,
            "profile_date": profile.profile_date,
            "latitude": profile.latitude,
            "longitude": profile.longitude,
            "data_mode": profile.data_mode,
            "level_idx": level.level_idx,
            "pressure_dbar": level.pressure_dbar,
            "pres_qc": level.pres_qc,
            "temp_c": level.temp_c,
            "temp_qc": level.temp_qc,
            "psal_psu": level.psal_psu,
            "psal_qc": level.psal_qc,
            "source_file": source_file,
        }
        for level in profile.levels
    ]
    return profile_row, measurement_rows


def _write_atomic(table: pa.Table, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f"{target.name}.part")
    pq.write_table(table, temporary)
    temporary.replace(target)


def transform_profiles(parse_results: list[ParseResult], processed_dir: Path) -> tuple[Path, Path]:
    """Flatten parsed profiles into measurement and profile metadata Parquet files."""
    profile_rows: list[dict] = []
    measurement_rows: list[dict] = []

    for result in parse_results:
        source_file = result.source.as_posix()
        for profile in result.profiles:
            profile_row, rows = _profile_rows(profile, source_file)
            profile_rows.append(profile_row)
            measurement_rows.extend(rows)

    profiles_table = pa.Table.from_pylist(profile_rows, schema=PROFILES_SCHEMA)
    measurements_table = pa.Table.from_pylist(measurement_rows, schema=MEASUREMENTS_SCHEMA)

    processed_dir = Path(processed_dir)
    profiles_path = processed_dir / "profiles.parquet"
    measurements_path = processed_dir / "measurements.parquet"
    _write_atomic(profiles_table, profiles_path)
    _write_atomic(measurements_table, measurements_path)
    return measurements_path, profiles_path
