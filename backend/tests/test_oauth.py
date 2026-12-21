import datetime as dt
from urllib.parse import parse_qs, urlparse

import pytest
from mcp.server.auth.provider import AuthorizationParams, RegistrationError
from mcp.shared.auth import OAuthClientInformationFull
from pydantic import AnyUrl
from sqlmodel import Session, select

from app.models import ApiToken, OAuthClient, OAuthCode, OAuthRequest, User
from app.services.api_token import find_user_by_secret
from app.services.oauth import (
    approve_request,
    create_request,
    deny_request,
    exchange_code,
    find_request,
    get_client,
    load_code,
    register_client,
)

NOW = dt.datetime(2026, 12, 20, 12, 0, tzinfo=dt.UTC)
CALLBACK = "http://localhost:33418/callback"


def client_info(redirect_uri: str = CALLBACK) -> OAuthClientInformationFull:
    return OAuthClientInformationFull(
        client_id="agent-1",
        client_name="Claude Code",
        redirect_uris=[AnyUrl(redirect_uri)],
        token_endpoint_auth_method="none",
    )


def params(redirect_uri: str = CALLBACK) -> AuthorizationParams:
    return AuthorizationParams(
        state="xyz",
        scopes=["recipes"],
        code_challenge="challenge",
        redirect_uri=AnyUrl(redirect_uri),
        redirect_uri_provided_explicitly=True,
        resource=None,
    )


@pytest.fixture
def agent(session: Session) -> OAuthClientInformationFull:
    info = client_info()
    register_client(session, info)
    return info


@pytest.mark.parametrize(
    "redirect_uri",
    [
        CALLBACK,
        "http://127.0.0.1:8080/cb",
        "https://claude.ai/api/mcp/auth_callback",
        "claude://claude.ai/mcp-auth-callback/sdk",
    ],
)
def test_client_with_a_local_or_https_address_is_registered(
    session: Session, redirect_uri: str
) -> None:
    register_client(session, client_info(redirect_uri))

    saved = get_client(session, "agent-1")
    assert saved is not None and saved.client_name == "Claude Code"


@pytest.mark.parametrize(
    "redirect_uri",
    [
        "http://example.com/callback",
        "ftp://localhost/callback",
        "claude://evil.example/mcp-auth-callback/sdk",
        "claude://claude.ai/other/path",
        "other://claude.ai/mcp-auth-callback/sdk",
    ],
)
def test_client_with_a_foreign_http_address_is_refused(
    session: Session, redirect_uri: str
) -> None:
    with pytest.raises(RegistrationError):
        register_client(session, client_info(redirect_uri))

    assert get_client(session, "agent-1") is None


def test_request_secret_is_not_stored_only_its_hash(
    session: Session, agent: OAuthClientInformationFull
) -> None:
    secret = create_request(session, "agent-1", params(), now=NOW)

    request = session.exec(select(OAuthRequest)).one()
    assert secret not in request.secret_hash
    assert len(request.secret_hash) == 64
    assert request.expires_at == NOW + dt.timedelta(minutes=10)


def test_expired_request_is_not_found_and_cannot_be_approved(
    session: Session, user: User, agent: OAuthClientInformationFull
) -> None:
    secret = create_request(session, "agent-1", params(), now=NOW)
    later = NOW + dt.timedelta(minutes=10)

    assert find_request(session, secret, now=later) is None
    assert approve_request(session, secret, user, now=later) is None
    assert find_request(session, "wrong", now=NOW) is None


def test_approval_makes_a_code_for_the_signed_in_user(
    session: Session, user: User, agent: OAuthClientInformationFull
) -> None:
    secret = create_request(session, "agent-1", params(), now=NOW)

    url = approve_request(session, secret, user, now=NOW)

    assert url is not None
    assert url.startswith(f"{CALLBACK}?code=") and url.endswith("&state=xyz")
    code = session.exec(select(OAuthCode)).one()
    assert code.user_id == user.id
    assert code.expires_at == NOW + dt.timedelta(minutes=5)
    assert find_request(session, secret, now=NOW) is None


def test_denial_sends_access_denied_and_drops_the_request(
    session: Session, agent: OAuthClientInformationFull
) -> None:
    secret = create_request(session, "agent-1", params(), now=NOW)

    url = deny_request(session, secret, now=NOW)

    assert url == f"{CALLBACK}?error=access_denied&state=xyz"
    assert find_request(session, secret, now=NOW) is None
    assert deny_request(session, secret, now=NOW) is None


def issued_code(session: Session, user: User) -> str:
    """Run the consent for agent-1 and return the code the agent would receive."""
    secret = create_request(session, "agent-1", params(), now=NOW)
    url = approve_request(session, secret, user, now=NOW)
    assert url is not None
    return parse_qs(urlparse(url).query)["code"][0]


def test_code_of_another_client_or_after_five_minutes_is_not_found(
    session: Session, user: User, agent: OAuthClientInformationFull
) -> None:
    code = issued_code(session, user)

    assert load_code(session, "agent-1", code, now=NOW) is not None
    assert load_code(session, "other", code, now=NOW) is None
    assert (
        load_code(session, "agent-1", code, now=NOW + dt.timedelta(minutes=5)) is None
    )


def test_exchange_gives_a_90_day_oauth_token_of_the_user(
    session: Session, user: User, agent: OAuthClientInformationFull
) -> None:
    code = issued_code(session, user)

    result = exchange_code(session, "agent-1", code, now=NOW)

    assert result is not None
    token, secret = result
    assert token.kind == "oauth" and token.name == "Claude Code"
    assert token.oauth_client_id == "agent-1"
    assert token.expires_at == NOW + dt.timedelta(days=90)
    found = find_user_by_secret(session, secret, now=NOW)
    assert found is not None and found.id == user.id


def test_code_works_only_once(
    session: Session, user: User, agent: OAuthClientInformationFull
) -> None:
    code = issued_code(session, user)

    assert exchange_code(session, "agent-1", code, now=NOW) is not None
    assert exchange_code(session, "agent-1", code, now=NOW) is None
    assert load_code(session, "agent-1", code, now=NOW) is None


def test_deleting_a_client_deletes_its_tokens(
    session: Session, user: User, agent: OAuthClientInformationFull
) -> None:
    exchange_code(session, "agent-1", issued_code(session, user), now=NOW)

    session.delete(session.get_one(OAuthClient, "agent-1"))
    session.commit()

    assert session.exec(select(ApiToken)).all() == []
