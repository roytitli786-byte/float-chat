import csv
import logging
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from io import StringIO
from typing import Iterable
from urllib.request import urlopen

logger = logging.getLogger("floatchat.pipeline.discover")

INDEX_COLUMNS = {
    "file",
    "date",
    "latitude",
    "longitude",
    "ocean",
    "profiler_type",
    "institution",
    "date_update",
}


@dataclass(frozen=True)
class Region:
    lon_min: float
    lon_max: float
    lat_min: float
    lat_max: float


REGION_BOXES = {
    "indian_ocean": Region(40.0, 110.0, -20.0, 25.0),
    "arabian_sea": Region(50.0, 78.0, 5.0, 25.0),
    "bay_of_bengal": Region(78.0, 98.0, 5.0, 23.0),
}


@dataclass(frozen=True)
class ProfileIndexEntry:
    file: str
    profile_date: datetime
    latitude: float
    longitude: float
    ocean: str
    profiler_type: str
    institution: str
    date_update: datetime | None
    dac: str
    wmo_id: int
    data_mode: str


def _parse_index_datetime(value: str) -> datetime:
    return datetime.strptime(value.strip(), "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)


def _parse_file_identity(relative_path: str) -> tuple[str, int, str]:
    parts = relative_path.split("/")
    if len(parts) < 3 or parts[1].isdigit() is False:
        raise ValueError("file path must contain a DAC and numeric WMO directory")

    filename = parts[-1]
    if not filename.endswith(".nc"):
        raise ValueError("profile file is not a netCDF file")

    data_mode = filename[0].upper() if filename else ""
    if data_mode not in {"R", "D"}:
        raise ValueError("profile file does not have a recognized data mode")

    return parts[0].lower(), int(parts[1]), data_mode


def parse_index(index_text: str) -> list[ProfileIndexEntry]:
    """Parse the official GDAC profile index into typed profile entries."""
    lines = [
        line.lstrip("\ufeff")
        for line in index_text.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if not lines:
        return []

    reader = csv.DictReader(StringIO("\n".join(lines)))
    if reader.fieldnames is None or not INDEX_COLUMNS.issubset(reader.fieldnames):
        missing = INDEX_COLUMNS.difference(reader.fieldnames or [])
        raise ValueError(f"GDAC index is missing columns: {sorted(missing)}")

    entries: list[ProfileIndexEntry] = []
    for row_number, row in enumerate(reader, start=2):
        try:
            relative_path = row["file"].strip()
            dac, wmo_id, data_mode = _parse_file_identity(relative_path)
            date_update = None
            if row["date_update"].strip():
                date_update = _parse_index_datetime(row["date_update"])

            entries.append(
                ProfileIndexEntry(
                    file=relative_path,
                    profile_date=_parse_index_datetime(row["date"]),
                    latitude=float(row["latitude"]),
                    longitude=float(row["longitude"]),
                    ocean=row["ocean"].strip(),
                    profiler_type=row["profiler_type"].strip(),
                    institution=row["institution"].strip(),
                    date_update=date_update,
                    dac=dac,
                    wmo_id=wmo_id,
                    data_mode=data_mode,
                )
            )
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            logger.warning("Skipping malformed GDAC index row %d: %s", row_number, exc)

    return entries


def _boundary(value: date | datetime, is_end: bool) -> datetime:
    if isinstance(value, datetime):
        boundary = value
    else:
        boundary = datetime.combine(value, time.max if is_end else time.min)

    if boundary.tzinfo is None:
        return boundary.replace(tzinfo=timezone.utc)
    return boundary.astimezone(timezone.utc)


def filter_profiles(
    entries: Iterable[ProfileIndexEntry],
    *,
    start: date | datetime | None = None,
    end: date | datetime | None = None,
    region: Region | None = None,
    dac: str | None = None,
    wmo_id: int | None = None,
) -> list[ProfileIndexEntry]:
    """Apply inclusive date, region, DAC, and float-WMO filters."""
    start_dt = _boundary(start, is_end=False) if start is not None else None
    end_dt = _boundary(end, is_end=True) if end is not None else None
    dac_normalized = dac.lower() if dac else None

    matches: list[ProfileIndexEntry] = []
    for entry in entries:
        if start_dt is not None and entry.profile_date < start_dt:
            continue
        if end_dt is not None and entry.profile_date > end_dt:
            continue
        if region is not None:
            if not region.lon_min <= entry.longitude <= region.lon_max:
                continue
            if not region.lat_min <= entry.latitude <= region.lat_max:
                continue
        if dac_normalized is not None and entry.dac != dac_normalized:
            continue
        if wmo_id is not None and entry.wmo_id != wmo_id:
            continue
        matches.append(entry)

    return matches


def fetch_index(index_url: str, timeout_seconds: int = 30) -> str:
    """Fetch the official profile index text from the GDAC."""
    with urlopen(index_url, timeout=timeout_seconds) as response:
        return response.read().decode("utf-8")
