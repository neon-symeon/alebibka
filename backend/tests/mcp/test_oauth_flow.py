"""An agent signs in over OAuth, step by step, as Claude Code does."""

import base64
import hashlib
from typing import Any
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import User
from app.services.oauth import approve_request

from .helpers import result_of, rpc

CALLBACK = "http://localhost:33418/callback"
VERIFIER = "v" * 50


def challenge_of(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def register(mcp: TestClient, redirect_uri: str = CALLBACK) -> Any:
    return mcp.post(
        "/register",
        json={
            "client_name": "Claude Code",
            "redirect_uris": [redirect_uri],
            "token_endpoint_auth_method": "none",
        },
    )


def start(mcp: TestClient, client_id: str, verifier: str = VERIFIER) -> str:
    """/authorize; returns the secret of the consent page the browser is sent to."""
    response = mcp.get(
        "/authorize",
        params={
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": CALLBACK,
            "code_challenge": challenge_of(verifier),
            "code_challenge_method": "S256",
            "state": "xyz",
            "resource": "http://localhost/mcp",
        },
        follow_redirects=False,
    )
    assert response.status_code == 302, response.text
    location = urlparse(response.headers["location"])
    assert location.path == "/polacz-agenta"
    return parse_qs(location.query)["request"][0]


def sign_in(session: Session, user: User, mcp: TestClient, verifier: str = VERIFIER):
    """Register, authorize and allow; returns (client_id, code)."""
    client_id = register(mcp).json()["client_id"]
    secret = start(mcp, client_id, verifier)
    redirect = approve_request(session, secret, user)
    assert redirect is not None
    query = parse_qs(urlparse(redirect).query)
    assert query["state"] == ["xyz"]
    return client_id, query["code"][0]


def swap(mcp: TestClient, client_id: str, code: str, verifier: str = VERIFIER) -> Any:
    return mcp.post(
        "/token",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": verifier,
            "client_id": client_id,
            "redirect_uri": CALLBACK,
        },
    )


def test_the_protected_resource_names_this_site_as_its_authorization_server(
    mcp: TestClient,
) -> None:
    response = mcp.get("/.well-known/oauth-protected-resource/mcp")

    assert response.status_code == 200
    assert response.json()["authorization_servers"] == ["http://localhost/"]
    assert response.json()["resource"] == "http://localhost/mcp"


def test_the_protected_resource_is_also_served_at_the_root(mcp: TestClient) -> None:
    root = mcp.get("/.well-known/oauth-protected-resource")
    under_mcp = mcp.get("/.well-known/oauth-protected-resource/mcp")

    assert root.status_code == 200
    assert root.json() == under_mcp.json()


def test_the_401_names_the_metadata_and_the_scope(mcp: TestClient) -> None:
    header = rpc(mcp, "tools/list", {}, None).headers["www-authenticate"]

    assert "resource_metadata=" in header
    assert 'scope="recipes"' in header


def test_the_authorization_server_metadata_offers_registration_and_s256(
    mcp: TestClient,
) -> None:
    metadata = mcp.get("/.well-known/oauth-authorization-server").json()

    assert metadata["registration_endpoint"] == "http://localhost/register"
    assert "S256" in metadata["code_challenge_methods_supported"]


def test_an_agent_registers_with_a_local_callback(mcp: TestClient) -> None:
    assert register(mcp).status_code == 201


def test_the_claude_desktop_app_registers_with_its_own_address(
    mcp: TestClient,
) -> None:
    response = register(mcp, "claude://claude.ai/mcp-auth-callback/sdk")

    assert response.status_code == 201


def test_registration_refuses_plain_http_on_another_host(mcp: TestClient) -> None:
    assert register(mcp, "http://example.com/callback").status_code == 400


def test_the_whole_flow_ends_with_a_token_that_works_in_mcp_and_in_the_rest_api(
    mcp: TestClient, session: Session, user: User
) -> None:
    client_id, code = sign_in(session, user, mcp)

    response = swap(mcp, client_id, code)

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"].lower() == "bearer"
    assert body["expires_in"] == 90 * 24 * 3600
    assert "refresh_token" not in body
    call = rpc(
        mcp,
        "tools/call",
        {"name": "get_recipes", "arguments": {}},
        body["access_token"],
    )
    assert "isError" not in result_of(call) or not result_of(call)["isError"]
    rest = mcp.get(
        "/api/v1/recipes", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert rest.status_code == 200


def test_a_wrong_code_verifier_is_refused(
    mcp: TestClient, session: Session, user: User
) -> None:
    client_id, code = sign_in(session, user, mcp)

    response = swap(mcp, client_id, code, verifier="w" * 50)

    assert response.status_code == 400
    assert response.json()["error"] == "invalid_grant"


def test_a_code_works_only_once(mcp: TestClient, session: Session, user: User) -> None:
    client_id, code = sign_in(session, user, mcp)
    assert swap(mcp, client_id, code).status_code == 200

    response = swap(mcp, client_id, code)

    assert response.status_code == 400
    assert response.json()["error"] == "invalid_grant"


def test_a_revoked_token_is_refused_by_mcp(
    mcp: TestClient, session: Session, user: User
) -> None:
    client_id, code = sign_in(session, user, mcp)
    token = swap(mcp, client_id, code).json()["access_token"]

    revoked = mcp.post("/revoke", data={"token": token, "client_id": client_id})

    assert revoked.status_code == 200
    response = rpc(mcp, "tools/call", {"name": "get_recipes", "arguments": {}}, token)
    assert response.status_code == 401


def authorize(mcp: TestClient, resource: str | None) -> Any:
    """/authorize of a registered client; no resource parameter when None."""
    client_id = register(mcp).json()["client_id"]
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": CALLBACK,
        "code_challenge": challenge_of(VERIFIER),
        "code_challenge_method": "S256",
        "state": "xyz",
    }
    if resource is not None:
        params["resource"] = resource
    return mcp.get("/authorize", params=params, follow_redirects=False)


@pytest.mark.parametrize(
    "resource", [None, "http://localhost/mcp", "http://localhost/mcp/"]
)
def test_authorize_accepts_this_resource_or_none(
    mcp: TestClient, resource: str | None
) -> None:
    response = authorize(mcp, resource)

    assert urlparse(response.headers["location"]).path == "/polacz-agenta"


@pytest.mark.parametrize(
    "resource", ["https://evil.example/mcp", "http://localhost/api/v1"]
)
def test_authorize_refuses_another_resource(mcp: TestClient, resource: str) -> None:
    response = authorize(mcp, resource)

    location = urlparse(response.headers["location"])
    assert location.netloc == "localhost:33418"
    assert parse_qs(location.query)["error"] == ["invalid_target"]
