"""The environment for tests, set before the app is imported.

pytest loads this module as a plugin before conftest.py (`-p tests.environment` in
pyproject.toml), so the app's settings, read when the app is imported, already see
the test database and fake keys. A plain import at the top of conftest.py would not
do: sorting the imports puts `import app.models` first, and the app would read the
real .env.
"""

import atexit
import os
import shutil
import tempfile
from pathlib import Path

from pydantic import PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import make_url


class TestDatabaseSettings(BaseSettings):
    """TEST_DATABASE_URL from the environment, else from .env.test in backend/.

    The path is fixed relative to this file, so pytest may start from any folder; the
    server hook copies .env.test into backend/ of its clone of the repository.
    """

    test_database_url: PostgresDsn

    model_config = SettingsConfigDict(
        env_file=Path(__file__).parent.parent / ".env.test"
    )


def read_test_database_url() -> str:
    """The test database address; any database without the _t ending is refused.

    The engine fixture drops every table in the database it gets, so it must never get
    the development or the production one. The ending is _t, not _test, because
    MyDevil cuts database names to 16 characters: p1075_alebibka_t.
    """
    settings = TestDatabaseSettings()  # pyright: ignore[reportCallIssue]
    url = str(settings.test_database_url)
    name = make_url(url).database or ""
    if not name.endswith("_t"):
        raise RuntimeError(f"{name!r} is not a test database: its name must end in _t")
    return url


TEST_DATABASE_URL = read_test_database_url()

# Photos saved by tests go to a fresh folder, removed when the run ends, so a test
# never writes into the project's media/ folder.
MEDIA_DIR = tempfile.mkdtemp(prefix="alebibka-media-")
atexit.register(shutil.rmtree, MEDIA_DIR, ignore_errors=True)

# Environment variables win over .env, so the app gets the test database and fake
# keys; real keys never reach a test. The server hook has no .env at all.
os.environ.update(
    DATABASE_URL=TEST_DATABASE_URL,
    GOOGLE_CLIENT_ID="test-client-id",
    GOOGLE_CLIENT_SECRET="test-client-secret",
    SESSION_SECRET="test-session-secret",
    SESSION_HTTPS_ONLY="false",
    ADMIN_EMAILS='["admin@example.com"]',
    MEDIA_DIR=MEDIA_DIR,
    PUBLIC_URL="http://localhost",
)
