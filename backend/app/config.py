from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from pydantic import AnyHttpUrl, PostgresDsn, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "aleBibka"
    database_url: PostgresDsn

    google_client_id: str
    google_client_secret: SecretStr  # SecretStr hides the value in repr and logs

    # signs the session cookie; the cookie is readable, only tamper-proof
    session_secret: SecretStr
    # cookie sent over HTTPS only; set SESSION_HTTPS_ONLY=false for http://localhost
    session_https_only: bool = True

    # accounts that get is_admin on first sign-in; in .env a JSON list: ["a@b.pl"]
    admin_emails: list[str] = []

    # uploaded recipe photos, served at /media. No default: start.sh runs in app/, so a
    # relative default would put the photos inside app/ on the server, and rsync
    # --delete in the deploy hook removes every file the repository lacks.
    media_dir: Path

    # the built frontend (frontend/dist), served at /; unset, the app serves the API
    # alone, as in tests and local work with the Vite dev server
    frontend_dir: Path | None = None

    # the address of this app as users reach it: https://alebibka.pl on the server.
    # The MCP server names itself with it, and takes its host as the one it accepts.
    # No default, on purpose: a localhost address would reach outside clients, and a
    # required field would stop the app at start until the server's .env has it (a
    # new field goes first as code, then as a line in .env). Unset, the MCP server
    # stays off and answers 503; the REST API is not touched.
    public_url: AnyHttpUrl | None = None

    model_config = SettingsConfigDict(env_file=".env")

    @property
    def public_base(self) -> str | None:
        """public_url without the trailing slash, or None when it is not set."""
        return str(self.public_url).rstrip("/") if self.public_url else None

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
