from datetime import date
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class PipelineSettings(BaseSettings):
    gdac_root: str = "https://data-argo.ifremer.fr"
    index_url: str = "https://data-argo.ifremer.fr/ar_index_global_prof.txt"
    default_region: str = "indian_ocean"
    default_start: date = date(2024, 1, 1)
    default_end: date = date(2024, 12, 31)
    default_dac: str | None = None
    default_wmo: int | None = None
    index_timeout_seconds: int = 30
    raw_dir: Path = Path("data/raw")
    processed_dir: Path = Path("data/processed")
    download_timeout_seconds: int = 60
    download_retries: int = 3
    download_retry_backoff_seconds: float = 2.0
    download_rate_limit_seconds: float = 1.0
    download_user_agent: str = "FloatChat-IQ/1.0"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="ARGO_PIPELINE_",
        extra="ignore",
    )


pipeline_settings = PipelineSettings()
