from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Engineering Intelligence Hub"
    environment: str = "development"
    log_level: str = "INFO"
    repository_root: Path = Path("repositories")
    database_path: Path = Path("data/engineering_intelligence.db")

    model_config = SettingsConfigDict(
        env_prefix="EIH_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
