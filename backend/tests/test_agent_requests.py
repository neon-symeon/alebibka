"""Returning to the consent page after Google, and the answers the page sends."""

from collections.abc import Callable
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.responses import RedirectResponse
from fastapi.testclient import TestClient
from mcp.server.auth.provider import AuthorizationParams
from mcp.shared.auth import OAuthClientInformationFull
from pydantic import AnyUrl
from sqlmodel import Session, select

from app.auth import oauth
from app.models import OAuthCode, User
from app.services.oauth import create_request, register_client

OLA = {"sub": "google-sub-ola", "email": "ola@example.com", "name": "Ola"}
CALLBACK = "http://localhost:33418/callback"


def come_back_from_google(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, next: str | None
) -> str:
    """Log in with this next, answer as Google would; returns where we are sent."""

    async def to_google(request, redirect_uri):
        return RedirectResponse("https://accounts.google.com/")

    async def google_says(request) -> dict:
        return {"userinfo": OLA}

    monkeypatch.setattr(oauth.google, "authorize_redirect", to_google)
    monkeypatch.setattr(oauth.google, "authorize_access_token", google_says)
    client.get("/api/auth/login", params={"next": next} if next else {})
    response = client.get("/api/auth/callback?code=x&state=y", follow_redirects=False)
    return response.headers["location"]


def test_sign_in_returns_to_the_page_named_in_next(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    where = "/polacz-agenta?request=abc"

    assert come_back_from_google(client, monkeypatch, where) == where


def test_next_is_used_only_once(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    come_back_from_google(client, monkeypatch, "/polacz-agenta?request=abc")

    assert come_back_from_google(client, monkeypatch, None) == "/"


@pytest.mark.parametrize(
    "next", ["//evil.example", "https://evil.example", "/\\evil.example", "evil"]
)
def test_next_outside_this_site_is_ignored(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, next: str
) -> None:
    assert come_back_from_google(client, monkeypatch, next) == "/"


@pytest.fixture
def secret(session: Session) -> str:
    """The consent-page secret of a request from a registered agent."""
    register_client(
        session,
        OAuthClientInformationFull(
            client_id="agent-1",
            client_name="Claude Code",
            redirect_uris=[AnyUrl(CALLBACK)],
            token_endpoint_auth_method="none",
        ),
    )
    params = AuthorizationParams(
        state="xyz",
        scopes=["recipes"],
        code_challenge="challenge",
        redirect_uri=AnyUrl(CALLBACK),
        redirect_uri_provided_explicitly=True,
    )
    return create_request(session, "agent-1", params)


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/auth/agent-requests/{secret}"),
        ("post", "/api/auth/agent-requests/{secret}/approve"),
        ("post", "/api/auth/agent-requests/{secret}/deny"),
    ],
)
def test_the_request_endpoints_need_a_signed_in_user(
    client: TestClient, secret: str, method: str, path: str
) -> None:
    response = client.request(method, path.format(secret=secret))

    assert response.status_code == 401


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/auth/agent-requests/nope"),
        ("post", "/api/auth/agent-requests/nope/approve"),
        ("post", "/api/auth/agent-requests/nope/deny"),
    ],
)
def test_an_unknown_request_is_404(
    client: TestClient,
    sign_in_as: Callable[[User], None],
    user: User,
    method: str,
    path: str,
) -> None:
    sign_in_as(user)

    assert client.request(method, path).status_code == 404


def test_the_page_learns_who_is_asking_and_where_the_code_goes(
    client: TestClient, sign_in_as: Callable[[User], None], user: User, secret: str
) -> None:
    sign_in_as(user)

    body = client.get(f"/api/auth/agent-requests/{secret}").json()

    assert body["client_name"] == "Claude Code"
    assert body["redirect_host"] == "localhost:33418"


def test_allow_gives_the_agent_a_code_that_belongs_to_the_signed_in_user(
    client: TestClient,
    sign_in_as: Callable[[User], None],
    session: Session,
    user: User,
    secret: str,
) -> None:
    sign_in_as(user)

    response = client.post(f"/api/auth/agent-requests/{secret}/approve")

    assert response.status_code == 200
    back = urlparse(response.json()["redirect_url"])
    assert back.netloc == "localhost:33418"
    assert parse_qs(back.query)["state"] == ["xyz"]
    assert session.exec(select(OAuthCode)).one().user_id == user.id
    assert client.get(f"/api/auth/agent-requests/{secret}").status_code == 404


def test_deny_sends_access_denied_and_spends_the_request(
    client: TestClient, sign_in_as: Callable[[User], None], user: User, secret: str
) -> None:
    sign_in_as(user)

    response = client.post(f"/api/auth/agent-requests/{secret}/deny")

    query = parse_qs(urlparse(response.json()["redirect_url"]).query)
    assert query["error"] == ["access_denied"]
    assert client.post(f"/api/auth/agent-requests/{secret}/approve").status_code == 404
