import numpy as np
import xarray as xr
from app.ingestion.qc_processor import extract_qc_records


def _make_mock_argo_dataset() -> xr.Dataset:
    times = np.array(["2026-12-01T06:00:00", "2026-12-01T06:00:00"], dtype="datetime64[s]")
    return xr.Dataset(
        data_vars={
            "LATITUDE": ("N_POINTS", [15.2, 15.2]),
            "LONGITUDE": ("N_POINTS", [68.4, 68.4]),
            "TIME": ("N_POINTS", times),
            "PLATFORM_NUMBER": ("N_POINTS", [2902201, 2902201]),
            "CYCLE_NUMBER": ("N_POINTS", [42, 42]),
            "DIRECTION": ("N_POINTS", ["A", "A"]),
            "PRES": ("N_POINTS", [10.0, 50.0]),
            "PRES_QC": ("N_POINTS", [1, 1]),
            "TEMP": ("N_POINTS", [28.4, 99.9]),
            "TEMP_QC": ("N_POINTS", [1, 4]),  # Row 1 good (1), Row 2 bad (4)
            "PSAL": ("N_POINTS", [36.1, 35.8]),
            "PSAL_QC": ("N_POINTS", [1, 1]),
        }
    )


def test_extract_qc_records_filters_bad_flags_when_strict():
    ds = _make_mock_argo_dataset()
    records = extract_qc_records(ds, strict_qc=True)

    assert len(records) == 1
    rec = records[0]
    assert rec["wmo_id"] == 2902201
    assert rec["temp_c"] == 28.4
    assert rec["depth_m"] is not None and rec["depth_m"] > 0
    assert rec["cons_temp_c"] is not None
    assert rec["abs_sal_gkg"] is not None
    assert rec["sigma0_kgm3"] is not None


def test_extract_qc_records_keeps_all_flags_when_unfiltered():
    ds = _make_mock_argo_dataset()
    records = extract_qc_records(ds, strict_qc=False)
    assert len(records) == 2
