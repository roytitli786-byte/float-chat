from datetime import datetime, timezone

import numpy as np
import xarray as xr

from pipeline.parse import parse_profile_file


def test_parse_profile_file_uses_adjusted_for_delayed_and_raw_for_realtime(tmp_path):
    path = tmp_path / "sample_profiles.nc"
    ds = xr.Dataset(
        data_vars={
            "PLATFORM_NUMBER": ("N_PROF", np.array(["2902201", "2902202"], dtype="S7")),
            "CYCLE_NUMBER": ("N_PROF", [42, 43]),
            "JULD": (
                "N_PROF",
                np.array(["2024-01-01T00:00:00", "2024-01-02T00:00:00"], dtype="datetime64[s]"),
            ),
            "LATITUDE": ("N_PROF", [15.0, 16.0]),
            "LONGITUDE": ("N_PROF", [70.0, 71.0]),
            "DATA_MODE": ("N_PROF", np.array(["D", "R"], dtype="S1")),
            "PRES": (
                ("N_PROF", "N_LEVELS"),
                [[1.0, 2.0, 3.0], [4.0, 5.0, 99999.0]],
            ),
            "PRES_QC": (
                ("N_PROF", "N_LEVELS"),
                np.array([[b"1", b"2", b"4"], [b"1", b"1", b"1"]], dtype="S1"),
            ),
            "TEMP": (
                ("N_PROF", "N_LEVELS"),
                [[20.0, 21.0, 22.0], [24.0, 25.0, 99999.0]],
            ),
            "TEMP_QC": (
                ("N_PROF", "N_LEVELS"),
                np.array([[b"1", b"2", b"4"], [b"1", b"1", b"1"]], dtype="S1"),
            ),
            "PSAL": (
                ("N_PROF", "N_LEVELS"),
                [[35.0, 35.1, 35.2], [36.0, 36.1, 99999.0]],
            ),
            "PSAL_QC": (
                ("N_PROF", "N_LEVELS"),
                np.array([[b"1", b"2", b"4"], [b"1", b"1", b"1"]], dtype="S1"),
            ),
            "PRES_ADJUSTED": (
                ("N_PROF", "N_LEVELS"),
                [[10.0, 20.0, 99999.0], [40.0, 50.0, 60.0]],
            ),
            "PRES_ADJUSTED_QC": (
                ("N_PROF", "N_LEVELS"),
                np.array([[b"1", b"2", b"1"], [b"1", b"1", b"1"]], dtype="S1"),
            ),
            "TEMP_ADJUSTED": (
                ("N_PROF", "N_LEVELS"),
                [[30.0, 31.0, 99999.0], [44.0, 45.0, 46.0]],
            ),
            "TEMP_ADJUSTED_QC": (
                ("N_PROF", "N_LEVELS"),
                np.array([[b"1", b"2", b"1"], [b"1", b"1", b"1"]], dtype="S1"),
            ),
            "PSAL_ADJUSTED": (
                ("N_PROF", "N_LEVELS"),
                [[37.0, 37.1, 99999.0], [38.0, 38.1, 38.2]],
            ),
            "PSAL_ADJUSTED_QC": (
                ("N_PROF", "N_LEVELS"),
                np.array([[b"1", b"2", b"1"], [b"1", b"1", b"1"]], dtype="S1"),
            ),
        }
    )
    ds.to_netcdf(path, engine="netcdf4")

    result = parse_profile_file(path)

    assert result.error is None
    assert len(result.profiles) == 2
    delayed, realtime = result.profiles
    assert delayed.data_mode == "D"
    assert delayed.profile_date == datetime(2024, 1, 1, tzinfo=timezone.utc)
    assert [level.pressure_dbar for level in delayed.levels] == [10.0, 20.0]
    assert [level.temp_c for level in delayed.levels] == [30.0, 31.0]
    assert realtime.data_mode == "R"
    assert [level.pressure_dbar for level in realtime.levels] == [4.0, 5.0]
    assert [level.temp_c for level in realtime.levels] == [24.0, 25.0]


def test_parse_profile_file_logs_and_returns_error_for_corrupt_file(tmp_path):
    path = tmp_path / "corrupt.nc"
    path.write_bytes(b"not a netCDF file")

    result = parse_profile_file(path)

    assert result.error is not None
    assert result.profiles == ()
