from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "FloatChat Backend"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/floatchat"
    groq_api_key: str = ""
    llm_model: str = "llama-3.1-8b-instant"
    chroma_persist_dir: str = "./chroma_data"
    argo_src: str = "erddap"  # e.g., "erddap" or "gdac"
    sync_lookback_days: int = 7
    default_max_rows: int = 500
    sync_interval_seconds: int = 900

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()