"""Fixtures for every test: a PostgreSQL test database and a session rolled back after
each test.

The test database address and the fake keys are set earlier, in tests/environment.py,
which pytest loads before this file (see [tool.pytest.ini_options] in pyproject.toml).
"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlmodel import Session, SQLModel, create_engine

import app.models  # registers every table in SQLModel.metadata
from app import app
from app.db import get_session
from app.models import User
from tests.environment import TEST_DATABASE_URL


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """One engine for the whole run, with tables built fresh from the models.

    drop_all first removes what the previous run left behind, so a changed model never
    meets an old table. Migrations are not used: the data migration with the Christmas
    Eve recipes needs an admin and would fill the tables with recipes.
    """
    engine = create_engine(TEST_DATABASE_URL)
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    """A session inside a transaction that is rolled back after the test.

    With create_savepoint, session.commit() in a test or in the app only releases the
    session's SAVEPOINT; the outer transaction stays open, and rolling it back removes
    everything the test wrote. Recipe from the SQLAlchemy docs, "Joining a Session into
    an External Transaction (such as for test suites)".

    The outer transaction is never committed, so a DEFERRABLE INITIALLY DEFERRED
    constraint would never be checked here: a test expecting the database to reject a
    row would stop catching the error. Every constraint today is checked at once.
    """
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(
            bind=connection, join_transaction_mode="create_savepoint"
        ) as session:
            yield session
        transaction.rollback()


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    """The app with a fresh session per request, like get_session in app/db.py.

    Each request gets its own session on the test's connection, closed when the
    request ends, so a relationship read after that fails here as in production.
    Its commit only releases its own SAVEPOINT, so the test's rollback still removes
    everything.
    """

    def get_test_session() -> Iterator[Session]:
        with Session(
            bind=session.connection(), join_transaction_mode="create_savepoint"
        ) as request_session:
            yield request_session

    app.dependency_overrides[get_session] = get_test_session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


@pytest.fixture
def user(session: Session) -> User:
    """A saved user who owns the recipes in tests."""
    user = User(
        email="szymon@example.com", name="Szymon", google_sub="google-sub-szymon"
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user
