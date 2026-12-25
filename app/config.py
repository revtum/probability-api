"""Settings, read from the .env file or from environment variables."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # SecretStr prints as ********** so secrets don't end up in logs by accident.
    balldontlie_api_key: SecretStr = SecretStr("")
    odds_api_key: SecretStr = SecretStr("")
    postgres_password: SecretStr
    postgres_user: str = "probability"
    postgres_db: str = "probability"
    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5432

    @property
    def database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


class WebSettings(BaseSettings):
    """Separate from Settings, so the API can start without a database password."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Websites allowed to call this API from a browser, separated by commas.
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @property
    def origin_list(self) -> list[str]:
        return [item.strip() for item in self.allowed_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
