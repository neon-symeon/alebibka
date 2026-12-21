import datetime as dt
import hashlib
import secrets

from sqlmodel import Session, col, select

from ..models import ApiToken, User
from ..models.api_token import PERSONAL
from ..models.clock import utc_now

PREFIX = "abp_"
PERSONAL_TOKEN_DAYS = 90


def hash_token(secret: str) -> str:
    """The SHA-256 of a secret in hex; the secret itself is never stored."""
    return hashlib.sha256(secret.encode()).hexdigest()


def create_token(
    session: Session,
    user: User,
    name: str,
    *,
    kind: str,
    days: int | None,
    oauth_client_id: str | None = None,
    now: dt.datetime | None = None,
) -> tuple[ApiToken, str]:
    """A new token for the user and its secret, which exists only in this result.

    days=None makes a token that never expires.
    """
    assert user.id is not None, f"{user!r} has not been saved yet"
    now = now or utc_now()
    secret = PREFIX + secrets.token_urlsafe(32)
    token = ApiToken.model_validate(
        {
            "name": name,
            "user_id": user.id,
            "token_hash": hash_token(secret),
            "kind": kind,
            "oauth_client_id": oauth_client_id,
            "created_at": now,
            "expires_at": now + dt.timedelta(days=days) if days is not None else None,
        }
    )
    session.add(token)
    session.commit()
    session.refresh(token)
    return token, secret


def create_personal_token(
    session: Session,
    user: User,
    name: str,
    *,
    days: int | None = PERSONAL_TOKEN_DAYS,
    now: dt.datetime | None = None,
) -> tuple[ApiToken, str]:
    """A token made by hand on the site; days=None means it never expires."""
    return create_token(session, user, name, kind=PERSONAL, days=days, now=now)


def list_tokens(session: Session, user: User) -> list[ApiToken]:
    """The user's tokens that are not revoked, newest first."""
    return list(
        session.exec(
            select(ApiToken)
            .where(ApiToken.user_id == user.id, col(ApiToken.revoked_at).is_(None))
            .order_by(col(ApiToken.created_at).desc(), col(ApiToken.id).desc())
        )
    )


def revoke_token(
    session: Session, user: User, token_id: int, *, now: dt.datetime | None = None
) -> bool:
    """Revoke one of the user's tokens; False when there is none like it."""
    token = session.get(ApiToken, token_id)
    if token is None or token.user_id != user.id:
        return False
    if token.revoked_at is None:
        token.revoked_at = now or utc_now()
        session.add(token)
        session.commit()
    return True


def find_user_by_secret(
    session: Session, secret: str, *, now: dt.datetime | None = None
) -> User | None:
    """The active user the secret belongs to, or None.

    A token that is unknown, revoked or expired, or whose user is inactive, gives
    None. A valid one gets its last_used_at set.
    """
    now = now or utc_now()
    token = session.exec(
        select(ApiToken).where(ApiToken.token_hash == hash_token(secret))
    ).first()
    if token is None or token.revoked_at is not None:
        return None
    if token.expires_at is not None and token.expires_at <= now:
        return None
    user = session.get(User, token.user_id)
    if user is None or not user.is_active:
        return None

    token.last_used_at = now
    session.add(token)
    session.commit()
    return user
