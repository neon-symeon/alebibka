import os
from collections.abc import Iterator

# Settings for tests, set before the app is imported: the server hook runs the tests
# in a fresh clone without .env, and real keys must never reach a test anyway.
# Environment variables win over .env, so local runs use these values too.
os.environ.update(
    DATABASE_URL="postgresql+psycopg://test:test@localhost/test",
    GOOGLE_CLIENT_ID="test-client-id",
    GOOGLE_CLIENT_SECRET="test-client-secret",
    SESSION_SECRET="test-session-secret",
    SESSION_HTTPS_ONLY="false",
    ADMIN_EMAILS='["admin@example.com"]',
)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

import app.models  # registers every table in SQLModel.metadata
from app import app
from app.db import POLISH_COLLATION, get_session
from app.models import User


def _lower(value: str | None) -> str | None:
    return None if value is None else value.lower()


POLISH_ALPHABET = "aąbcćdeęfghijklłmnńoóprsśtuvwxyzźż"


def _polish_key(text: str) -> tuple[list[int], str]:
    """Letters by their place in the Polish alphabet, case only breaks ties."""
    letters = [
        POLISH_ALPHABET.index(char) if char in POLISH_ALPHABET else 100 + ord(char)
        for char in text.lower()
    ]
    return letters, text


def _polish_collation(left: str, right: str) -> int:
    return (_polish_key(left) > _polish_key(right)) - (
        _polish_key(left) < _polish_key(right)
    )


@pytest.fixture
def engine() -> Iterator[Engine]:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    @event.listens_for(engine, "connect")
    def behave_like_postgresql(dbapi_connection, _record) -> None:
        # SQLite ignores foreign keys unless asked; PostgreSQL always enforces them.
        dbapi_connection.execute("PRAGMA foreign_keys=ON")
        # SQLite's lower() changes ASCII letters only ("Ż" stays); Python's str.lower
        # handles every letter, as PostgreSQL does with a UTF-8 ctype (C.UTF-8 on the
        # server, en_US.UTF-8 locally). A plain "C" ctype would lower ASCII only.
        # Deterministic, so indexes may use it.
        dbapi_connection.create_function("lower", 1, _lower, deterministic=True)
        # PostgreSQL sorts Polish text with the ICU collation pl-PL-x-icu; SQLite has
        # no ICU, so the same name gets a Python stand-in with the Polish alphabet.
        dbapi_connection.create_collation(POLISH_COLLATION, _polish_collation)

    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with Session(engine) as session:
        yield session


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def user(session: Session) -> User:
    user = User(
        email="szymon@example.com", name="Szymon", google_sub="google-sub-szymon"
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user
