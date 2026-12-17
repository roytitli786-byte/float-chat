from datetime import datetime, timezone
from pathlib import Path

from pipeline.load import load_parquet_files
from pipeline.parse import ParsedLevel, ParsedProfile, ParseResult
from pipeline.transform import transform_profiles


class _RecordingSession:
    def __init__(self):
        self.statements = []
        self.params = []
        self.committed = False
        self.rolled_back = False

    def execute(self, statement, params):
        self.statements.append(str(statement))
        self.params.append(params)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True


def test_load_parquet_files_uses_postgres_upserts(tmp_path):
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
    session = _RecordingSession()

    stats = load_parquet_files(profiles_path, measurements_path, session=session)

    assert stats == {"profiles_upserted": 1, "measurements_upserted": 2}
    assert session.committed is True
    assert len(session.statements) == 4
    assert "ON CONFLICT (wmo_id)" in session.statements[0]
    assert "ON CONFLICT (profile_id)" in session.statements[1]
    assert "ON CONFLICT (profile_id, level_idx)" in session.statements[2]
    assert session.params[0]["wmo_id"] == 2902201
