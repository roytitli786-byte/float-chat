import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import xarray as xr

logger = logging.getLogger("floatchat.pipeline.parse")

GOOD_QC_FLAGS = {1, 2}
FILL_VALUE = 99999.0


@dataclass(frozen=True)
class ParsedLevel:
    level_idx: int
    pressure_dbar: float
    pres_qc: int
    temp_c: float
    temp_qc: int
    psal_psu: float
    psal_qc: int


@dataclass(frozen=True)
class ParsedProfile:
    wmo_id: int
    cycle_number: int
    profile_date: datetime
    latitude: float
    longitude: float
    data_mode: str
    levels: tuple[ParsedLevel, ...]


@dataclass(frozen=True)
class ParseResult:
    source: Path
    profiles: tuple[ParsedProfile, ...]
    error: str | None = None


def _clean_float(value) -> float | None:
    if value is None or np.ma.is_masked(value):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(number) or number == FILL_VALUE:
        return None
    return number


def _clean_qc(value) -> int | None:
    if value is None or np.ma.is_masked(value):
        return None
    try:
        text = value.decode("utf-8").strip() if isinstance(value, bytes) else str(value).strip()
        number = int(float(text))
    except (AttributeError, TypeError, ValueError):
        return None
    return number


def _clean_text(value) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8").strip()
    return str(value).strip()


def _profile_value(ds: xr.Dataset, variable: str, profile_idx: int):
    values = ds[variable].values
    if values.ndim == 0:
        return values.item()
    if values.ndim == 1:
        return values[profile_idx]
    raise ValueError(f"{variable} has unsupported dimensions")


def _level_values(ds: xr.Dataset, variable: str, profile_idx: int) -> np.ndarray:
    values = ds[variable].values
    if values.ndim == 1 and ds.sizes.get("N_PROF") == 1:
        return values
    if values.ndim == 2:
        return values[profile_idx]
    raise ValueError(f"{variable} has unsupported dimensions")


def _to_datetime(value) -> datetime:
    if isinstance(value, np.datetime64):
        if np.isnat(value):
            raise ValueError("JULD is missing")
        seconds = value.astype("datetime64[s]").astype(int)
        return datetime.fromtimestamp(seconds, tz=timezone.utc)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
    if all(hasattr(value, attr) for attr in ("year", "month", "day", "hour", "minute", "second")):
        return datetime(
            value.year,
            value.month,
            value.day,
            value.hour,
            value.minute,
            value.second,
            tzinfo=timezone.utc,
        )
    raise ValueError("JULD is not a supported datetime")


def _parse_profile(ds: xr.Dataset, profile_idx: int, mode_hint: str | None) -> ParsedProfile:
    wmo = int(float(_clean_text(_profile_value(ds, "PLATFORM_NUMBER", profile_idx))))
    cycle = int(float(_profile_value(ds, "CYCLE_NUMBER", profile_idx)))
    profile_date = _to_datetime(_profile_value(ds, "JULD", profile_idx))
    latitude = _clean_float(_profile_value(ds, "LATITUDE", profile_idx))
    longitude = _clean_float(_profile_value(ds, "LONGITUDE", profile_idx))
    if latitude is None or longitude is None:
        raise ValueError("profile latitude or longitude is missing")

    if "DATA_MODE" in ds:
        data_mode = _clean_text(_profile_value(ds, "DATA_MODE", profile_idx)).upper()
    else:
        data_mode = (mode_hint or "").upper()
    if data_mode not in {"R", "A", "D"}:
        raise ValueError("profile data mode is missing or invalid")

    suffix = "_ADJUSTED" if data_mode == "D" else ""
    variable_names = {
        "pres": f"PRES{suffix}",
        "pres_qc": f"PRES{suffix}_QC",
        "temp": f"TEMP{suffix}",
        "temp_qc": f"TEMP{suffix}_QC",
        "psal": f"PSAL{suffix}",
        "psal_qc": f"PSAL{suffix}_QC",
    }
    missing = [name for name in variable_names.values() if name not in ds]
    if missing:
        raise ValueError(f"missing required variables: {', '.join(missing)}")

    values = {
        name: _level_values(ds, variable, profile_idx)
        for name, variable in variable_names.items()
    }
    level_count = len(values["pres"])
    if any(len(array) != level_count for array in values.values()):
        raise ValueError("level variable lengths do not match")

    levels: list[ParsedLevel] = []
    for level_idx in range(level_count):
        pres = _clean_float(values["pres"][level_idx])
        pres_qc = _clean_qc(values["pres_qc"][level_idx])
        temp = _clean_float(values["temp"][level_idx])
        temp_qc = _clean_qc(values["temp_qc"][level_idx])
        psal = _clean_float(values["psal"][level_idx])
        psal_qc = _clean_qc(values["psal_qc"][level_idx])

        if (
            pres is None
            or temp is None
            or psal is None
            or pres_qc not in GOOD_QC_FLAGS
            or temp_qc not in GOOD_QC_FLAGS
            or psal_qc not in GOOD_QC_FLAGS
        ):
            continue

        levels.append(
            ParsedLevel(
                level_idx=level_idx,
                pressure_dbar=pres,
                pres_qc=pres_qc,
                temp_c=temp,
                temp_qc=temp_qc,
                psal_psu=psal,
                psal_qc=psal_qc,
            )
        )

    return ParsedProfile(
        wmo_id=wmo,
        cycle_number=cycle,
        profile_date=profile_date,
        latitude=latitude,
        longitude=longitude,
        data_mode=data_mode,
        levels=tuple(levels),
    )


def parse_profile_file(path: Path, data_mode_hint: str | None = None) -> ParseResult:
    """Parse one Argo netCDF file, logging and skipping invalid profiles."""
    path = Path(path)
    try:
        with xr.open_dataset(path, decode_times=True, mask_and_scale=True) as ds:
            if "N_PROF" not in ds.sizes:
                raise ValueError("N_PROF dimension is missing")

            profiles: list[ParsedProfile] = []
            profile_count = ds.sizes["N_PROF"]
            for profile_idx in range(profile_count):
                try:
                    profiles.append(_parse_profile(ds, profile_idx, data_mode_hint))
                except (KeyError, IndexError, TypeError, ValueError) as exc:
                    logger.warning("Skipping invalid profile %d in %s: %s", profile_idx, path, exc)

            if not profiles:
                return ParseResult(path, (), "No valid profiles were parsed")
            return ParseResult(path, tuple(profiles))
    except (OSError, TypeError, ValueError) as exc:
        logger.warning("Skipping unreadable netCDF file %s: %s", path, exc)
        return ParseResult(path, (), str(exc))
