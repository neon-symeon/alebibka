"""The OAuth flow that lets an agent sign in to the MCP server on a user's behalf.

The agent registers, sends the user to the site, the user presses "Allow", and the
agent swaps the one-time code for a token. Secrets and codes are stored only as hashes.
"""

import datetime as dt
import secrets
from urllib.parse import urlparse

from mcp.server.auth.provider import (
    AuthorizationCode,
    AuthorizationParams,
    RegistrationError,
    construct_redirect_uri,
)
from mcp.shared.auth import OAuthClientInformationFull
from sqlmodel import Session, col, delete, select

from ..models import ApiToken, OAuthClient, OAuthCode, OAuthRequest, User
from ..models.api_token import OAUTH
from ..models.clock import utc_now
from .api_token import create_token, hash_token

REQUEST_MINUTES = 10
CODE_MINUTES = 5
OAUTH_TOKEN_DAYS = 90
# Claude Code waits for the sign-in result on http://localhost:<random port>/callback,
# so a refusal of plain http there would make it unable to connect at all. The code is
# sent back to the user's own computer only, and it is useless without the PKCE secret.
LOCAL_HOSTS = {"localhost", "127.0.0.1"}


# The Claude desktop app does not open the browser itself and finishes the sign-in
# through its own address, claude://claude.ai/mcp-auth-callback/sdk. Only this exact
# scheme, host and path prefix is allowed: any other custom scheme stays refused.
CLAUDE_APP_SCHEME = "claude"
CLAUDE_APP_HOST = "claude.ai"
CLAUDE_APP_PATH = "/mcp-auth-callback/"


def is_allowed_redirect(uri: str) -> bool:
    """https anywhere, http only on this computer (Claude Code listens there), or the
    Claude desktop app's own address."""
    parsed = urlparse(uri)
    if parsed.scheme == "https":
        return True
    if parsed.scheme == "http":
        return parsed.hostname in LOCAL_HOSTS
    return (
        parsed.scheme == CLAUDE_APP_SCHEME
        and parsed.hostname == CLAUDE_APP_HOST
        and parsed.path.startswith(CLAUDE_APP_PATH)
    )


def register_client(session: Session, info: OAuthClientInformationFull) -> None:
    """Save a self-registered agent; RegistrationError for a redirect URI we refuse."""
    for uri in info.redirect_uris or []:
        if not is_allowed_redirect(str(uri)):
            raise RegistrationError(
                "invalid_redirect_uri", f"Redirect URI not allowed: {uri}"
            )
    assert info.client_id is not None
    session.add(
        OAuthClient(client_id=info.client_id, info=info.model_dump(mode="json"))
    )
    session.commit()


def get_client(session: Session, client_id: str) -> OAuthClientInformationFull | None:
    client = session.get(OAuthClient, client_id)
    if client is None:
        return None
    return OAuthClientInformationFull.model_validate(client.info)


def create_request(
    session: Session,
    client_id: str,
    params: AuthorizationParams,
    *,
    now: dt.datetime | None = None,
) -> str:
    """Save the agent's /authorize call and return the secret for the consent page."""
    now = now or utc_now()
    # expired rows are removed here, so no separate cleanup job is needed
    session.exec(delete(OAuthRequest).where(col(OAuthRequest.expires_at) <= now))
    session.exec(delete(OAuthCode).where(col(OAuthCode.expires_at) <= now))
    secret = secrets.token_urlsafe(32)
    session.add(
        OAuthRequest(
            secret_hash=hash_token(secret),
            client_id=client_id,
            params=params.model_dump(mode="json"),
            created_at=now,
            expires_at=now + dt.timedelta(minutes=REQUEST_MINUTES),
        )
    )
    session.commit()
    return secret


def find_request(
    session: Session, secret: str, *, now: dt.datetime | None = None
) -> OAuthRequest | None:
    """The pending request the secret belongs to; None when unknown or expired."""
    request = session.exec(
        select(OAuthRequest).where(OAuthRequest.secret_hash == hash_token(secret))
    ).first()
    if request is None or request.expires_at <= (now or utc_now()):
        return None
    return request


def approve_request(
    session: Session, secret: str, user: User, *, now: dt.datetime | None = None
) -> str | None:
    """The user pressed "Allow": make a one-time code and return the agent's address.

    The code belongs to the signed-in user, not to anything stored in the request.
    None when the request is unknown or expired.
    """
    assert user.id is not None, f"{user!r} has not been saved yet"
    now = now or utc_now()
    request = find_request(session, secret, now=now)
    if request is None:
        return None
    params = AuthorizationParams.model_validate(request.params)
    code = secrets.token_urlsafe(32)
    session.add(
        OAuthCode(
            code_hash=hash_token(code),
            client_id=request.client_id,
            user_id=user.id,
            params=request.params,
            created_at=now,
            expires_at=now + dt.timedelta(minutes=CODE_MINUTES),
        )
    )
    session.delete(request)
    session.commit()
    return construct_redirect_uri(
        str(params.redirect_uri), code=code, state=params.state
    )


def deny_request(
    session: Session, secret: str, *, now: dt.datetime | None = None
) -> str | None:
    """The user pressed "Deny": drop the request and return the agent's error address."""
    request = find_request(session, secret, now=now)
    if request is None:
        return None
    params = AuthorizationParams.model_validate(request.params)
    session.delete(request)
    session.commit()
    return construct_redirect_uri(
        str(params.redirect_uri), error="access_denied", state=params.state
    )


def find_code(
    session: Session, client_id: str, code: str, *, now: dt.datetime | None = None
) -> OAuthCode | None:
    """The code, only when it was issued to this client and has not expired."""
    row = session.exec(
        select(OAuthCode).where(
            OAuthCode.code_hash == hash_token(code), OAuthCode.client_id == client_id
        )
    ).first()
    if row is None or row.expires_at <= (now or utc_now()):
        return None
    return row


def load_code(
    session: Session, client_id: str, code: str, *, now: dt.datetime | None = None
) -> AuthorizationCode | None:
    """The code in the shape the MCP SDK checks (PKCE, redirect URI) before the swap."""
    row = find_code(session, client_id, code, now=now)
    if row is None:
        return None
    params = AuthorizationParams.model_validate(row.params)
    return AuthorizationCode(
        code=code,
        scopes=params.scopes or [],
        expires_at=row.expires_at.timestamp(),
        client_id=client_id,
        code_challenge=params.code_challenge,
        redirect_uri=params.redirect_uri,
        redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly,
        resource=params.resource,
        subject=str(row.user_id),
    )


def exchange_code(
    session: Session, client_id: str, code: str, *, now: dt.datetime | None = None
) -> tuple[ApiToken, str] | None:
    """Swap a one-time code for a 90-day token and its secret; None for a bad code.

    The code is deleted in the same commit that saves the token, so it works once.
    """
    row = find_code(session, client_id, code, now=now)
    user = session.get(User, row.user_id) if row else None
    if row is None or user is None:
        return None
    client = get_client(session, client_id)
    name = (client.client_name if client else None) or "agent"
    session.delete(row)
    return create_token(
        session,
        user,
        name[:100],
        kind=OAUTH,
        days=OAUTH_TOKEN_DAYS,
        oauth_client_id=client_id,
        now=now,
    )


def find_oauth_token(
    session: Session, secret: str, *, now: dt.datetime | None = None
) -> ApiToken | None:
    """The active token that was issued through OAuth; None for any other."""
    token = session.exec(
        select(ApiToken).where(
            ApiToken.token_hash == hash_token(secret), ApiToken.kind == OAUTH
        )
    ).first()
    if token is None or token.revoked_at is not None:
        return None
    if token.expires_at is not None and token.expires_at <= (now or utc_now()):
        return None
    return token


def revoke_oauth_token(
    session: Session, client_id: str, secret: str, *, now: dt.datetime | None = None
) -> None:
    """Revoke the token, only when it was issued to this client; else do nothing."""
    token = find_oauth_token(session, secret, now=now)
    if token is None or token.oauth_client_id != client_id:
        return
    token.revoked_at = now or utc_now()
    session.add(token)
    session.commit()
