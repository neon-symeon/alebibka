"""Google sign-in without Google: the token exchange is replaced by a fake."""

import httpx2
import pytest
from authlib.integrations.starlette_client import OAuthError
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.auth import oauth
from app.models import User
from app.services.api_token import create_personal_token

OLA = {"sub": "google-sub-ola", "email": "ola@example.com", "name": "Ola"}
ADMIN = {"sub": "google-sub-admin", "email": "Admin@example.com", "name": "Admin"}


def sign_in(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, userinfo: dict
) -> httpx2.Response:
    """Come back from Google as this person; returns what /me says afterwards."""

    async def google_says(request) -> dict:
        return {"userinfo": userinfo}

    monkeypatch.setattr(oauth.google, "authorize_access_token", google_says)
    client.get("/api/auth/callback?code=x&state=y", follow_redirects=False)
    return client.get("/api/auth/me")


def test_sign_in_returns_to_the_home_page(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def google_says(request) -> dict:
        return {"userinfo": OLA}

    monkeypatch.setattr(oauth.google, "authorize_access_token", google_says)
    response = client.get("/api/auth/callback?code=x&state=y", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/"


def test_me_without_signing_in_is_401(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401


def test_first_sign_in_creates_the_account(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, session: Session
) -> None:
    response = sign_in(client, monkeypatch, OLA)

    assert response.status_code == 200
    assert response.json()["email"] == "ola@example.com"
    assert response.json()["is_admin"] is False
    saved = session.exec(select(User)).one()
    assert saved.google_sub == "google-sub-ola"


def test_me_does_not_show_google_sub(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    response = sign_in(client, monkeypatch, OLA)

    assert set(response.json()) == {"id", "email", "name", "is_admin"}


def test_admin_email_gets_is_admin_regardless_of_case(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # ADMIN_EMAILS in conftest is ["admin@example.com"]
    response = sign_in(client, monkeypatch, ADMIN)

    assert response.json()["is_admin"] is True


def test_second_sign_in_finds_the_same_account(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, session: Session
) -> None:
    first = sign_in(client, monkeypatch, OLA)
    second = sign_in(client, monkeypatch, {**OLA, "email": "ola.nowy@example.com"})

    assert second.json()["id"] == first.json()["id"]
    assert len(session.exec(select(User)).all()) == 1


def test_failed_google_sign_in_is_401(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def google_refuses(request) -> dict:
        raise OAuthError(error="access_denied")

    monkeypatch.setattr(oauth.google, "authorize_access_token", google_refuses)
    response = client.get("/api/auth/callback?error=access_denied")

    assert response.status_code == 401
    assert response.json()["detail"] == "Google sign-in failed: access_denied"


def test_logout_ends_the_session(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    sign_in(client, monkeypatch, OLA)

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_inactive_user_is_signed_out(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, session: Session
) -> None:
    sign_in(client, monkeypatch, OLA)
    ola = session.exec(select(User)).one()
    ola.is_active = False
    session.commit()

    assert client.get("/api/auth/me").status_code == 401


def test_personal_token_signs_in_the_rest_api(
    client: TestClient, session: Session, user: User
) -> None:
    secret = create_personal_token(session, user, "agent")[1]

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {secret}"})

    assert response.status_code == 200
    assert response.json()["email"] == user.email


def test_wrong_token_is_401_even_with_a_valid_cookie(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    sign_in(client, monkeypatch, OLA)

    response = client.get("/api/auth/me", headers={"Authorization": "Bearer abp_wrong"})

    assert response.status_code == 401


def test_bearer_scheme_in_any_letter_case_signs_in(
    client: TestClient, session: Session, user: User
) -> None:
    """RFC 9110: the name of the scheme is not case sensitive."""
    secret = create_personal_token(session, user, "agent")[1]

    response = client.get("/api/auth/me", headers={"Authorization": f"bearer {secret}"})

    assert response.status_code == 200


def test_another_scheme_leaves_the_decision_to_the_cookie(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A proxy in front of a test server may add Basic; it must not sign anyone out."""
    sign_in(client, monkeypatch, OLA)

    response = client.get("/api/auth/me", headers={"Authorization": "Basic dTpw"})

    assert response.status_code == 200


def test_a_rejected_token_names_both_ways_to_sign_in(client: TestClient) -> None:
    response = client.get("/api/auth/me", headers={"Authorization": "Bearer abp_x"})

    assert response.status_code == 401
    assert "Bearer" in response.headers["www-authenticate"]


@pytest.mark.parametrize("header", ["Bearer", "Bearer ", "bearer"])
def test_a_bearer_header_without_a_token_is_401_even_with_a_cookie(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, header: str
) -> None:
    """ "Bearer ${TOKEN}" with TOKEN unset must not fall back to the cookie."""
    sign_in(client, monkeypatch, OLA)

    response = client.get("/api/auth/me", headers={"Authorization": header})

    assert response.status_code == 401
