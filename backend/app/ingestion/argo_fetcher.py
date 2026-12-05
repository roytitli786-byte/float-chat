from datetime import datetime, timedelta, timezone
import argopy
import xarray as xr
from app.config import settings


def fetch_recent_argo_dataset(
    lon_min: float = 50.0,
    lon_max: float = 100.0,
    lat_min: float = -10.0,
    lat_max: float = 25.0,
    since_ts: datetime | None = None,
) -> xr.Dataset:
    """
    Fetch recent ARGO profile data from a real-time source (default: ERDDAP via argopy).
    Default box covers the North/Tropical Indian Ocean (Arabian Sea & Bay of Bengal).
    """
    now = datetime.now(timezone.utc)
    start_dt = since_ts if since_ts else now - timedelta(days=settings.sync_lookback_days)
    start_str = start_dt.strftime("%Y-%m-%d")
    end_str = now.strftime("%Y-%m-%d")

    fetcher = argopy.DataFetcher(src=settings.argo_src)
    ds = fetcher.region([lon_min, lon_max, lat_min, lat_max, 0, 2000, start_str, end_str]).to_xarray()
    return ds