from functools import lru_cache
from urllib.parse import urlparse

from pydantic import PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "aleBibka"
    database_url: PostgresDsn

    model_config = SettingsConfigDict(env_file=".env")

    @property
    def database_url_info(self) -> str:
        """Database URL with the password masked, safe for logs."""
        url = urlparse(str(self.database_url))
        if not url.password:
            return url.geturl()
        return url._replace(
            netloc=url.netloc.replace(f":{url.password}@", ":*****@")
        ).geturl()


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]
