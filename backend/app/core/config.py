from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "KramCo AI"
    app_version: str = "0.1.0"
    environment: str = "local"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/angie"
    market_data_enabled: bool = True
    market_data_symbols: str = "AAPL"
    ib_enabled: bool = True
    ib_host: str = "127.0.0.1"
    ib_port: int = 4001
    ib_client_id: int = 1
    ib_account: str | None = None

    model_config = SettingsConfigDict(env_prefix="ANGIE_", env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
