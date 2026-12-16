"""Settings from environment variables (or a .env file). Create once, import everywhere."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Tasks API"
    database_url: str = "sqlite:///./day12_tasks.db"
    page_size: int = 20


@lru_cache
def get_settings() -> Settings:
    return Settings()
