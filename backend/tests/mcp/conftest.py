"""Fixtures for the MCP tests: a client on the test database, tokens, callers."""

import contextlib
from collections.abc import Callable, Generator, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app import app
from app.db import get_session
from app.mcpServer import auth
from app.models import User
from app.services.api_token import create_personal_token

from .helpers import Call, result_of, rpc


@pytest.fixture
def mcp(session: Session, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """The app on the test database, served at http://localhost.

    The token check and the REST endpoints the tools call each open their own
    session on the test's connection, as the client fixture does. The same client
    also reaches the REST API, so a test can compare a tool with its endpoint.
    """

    @contextlib.contextmanager
    def open_test_session() -> Generator[Session]:
        with Session(
            bind=session.connection(), join_transaction_mode="create_savepoint"
        ) as tool_session:
            yield tool_session

    def get_test_session() -> Iterator[Session]:
        with open_test_session() as request_session:
            yield request_session

    monkeypatch.setattr(auth, "open_session", open_test_session)
    app.dependency_overrides[get_session] = get_test_session
    try:
        with TestClient(app, base_url="http://localhost") as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def caller(client: TestClient, secret: str) -> Call:
    """call_tool(name, **arguments) as the owner of this token."""

    def call_tool(name: str, **arguments: Any) -> dict[str, Any]:
        response = rpc(
            client, "tools/call", {"name": name, "arguments": arguments}, secret
        )
        return result_of(response)

    return call_tool


@pytest.fixture
def secret(session: Session, user: User) -> str:
    return create_personal_token(session, user, "test")[1]


@pytest.fixture
def call(mcp: TestClient, secret: str) -> Call:
    """Tool calls as the plain user."""
    return caller(mcp, secret)


@pytest.fixture
def admin_call(mcp: TestClient, session: Session, admin: User) -> Call:
    """Tool calls as the admin: occasions and shop sections are theirs to write."""
    return caller(mcp, create_personal_token(session, admin, "admin")[1])


@pytest.fixture
def other_call(mcp: TestClient, session: Session) -> Call:
    """Tool calls as a second plain user, who is nobody's author."""
    other = User(email="inna@example.com", name="Inna", google_sub="google-sub-inna")
    session.add(other)
    session.commit()
    return caller(mcp, create_personal_token(session, other, "inna")[1])


@pytest.fixture
def rest_get(mcp: TestClient, secret: str) -> Callable[[str], Any]:
    """GET of a REST path as the plain user, decoded."""

    def get(path: str) -> Any:
        response = mcp.get(
            f"/api/v1{path}", headers={"Authorization": f"Bearer {secret}"}
        )
        assert response.status_code == 200, response.text
        return response.json()

    return get
