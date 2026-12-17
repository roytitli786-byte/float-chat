from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq

from pipeline.parse import ParsedLevel, ParsedProfile, ParseResult
from pipeline.transform import transform_profiles


def test_transform_profiles_writes_tidy_measurements_and_metadata(tmp_path):
    profile = ParsedProfile(
        wmo_id=2902201,
        cycle_number=42,
        profile_date=datetime(2024, 1, 1, tzinfo=timezone.utc),
        latitude=15.0,
        longitude=70.0,
        data_mode="D",
        levels=(
            ParsedLevel(0, 10.0, 1, 30.0, 1, 37.0, 1),
            ParsedLevel(1, 20.0, 2, 31.0, 2, 37.1, 2),
        ),
    )
    result = ParseResult(
        source=Path("data/raw/aoml/2902201/profiles/D2902201_001.nc"),
        profiles=(profile,),
    )

    measurements_path, profiles_path = transform_profiles([result], tmp_path)

    measurements = pq.read_table(measurements_path).to_pylist()
    profiles = pq.read_table(profiles_path).to_pylist()
    assert len(measurements) == 2
    assert measurements[0]["pressure_dbar"] == 10.0
    assert measurements[1]["temp_c"] == 31.0
    assert len(profiles) == 1
    assert profiles[0]["wmo_id"] == 2902201
    assert profiles[0]["level_count"] == 2
