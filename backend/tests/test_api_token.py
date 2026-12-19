import datetime as dt

from sqlmodel import Session, select

from app.models import ApiToken, User
from app.services.api_token import (
    create_personal_token,
    find_user_by_secret,
    hash_token,
    list_tokens,
    revoke_token,
)

NOW = dt.datetime(2026, 12, 20, 12, 0, tzinfo=dt.UTC)


def test_secret_is_not_stored_only_its_hash(session: Session, user: User) -> None:
    token, secret = create_personal_token(session, user, "laptop", now=NOW)

    assert secret.startswith("abp_")
    assert token.token_hash == hash_token(secret)
    assert secret not in token.token_hash
    assert token.kind == "personal"
    assert token.expires_at == NOW + dt.timedelta(days=90)


def test_valid_secret_finds_the_user_and_marks_the_use(
    session: Session, user: User
) -> None:
    token, secret = create_personal_token(session, user, "laptop", now=NOW)

    found = find_user_by_secret(session, secret, now=NOW + dt.timedelta(days=1))

    assert found is not None and found.id == user.id
    session.refresh(token)
    assert token.last_used_at == NOW + dt.timedelta(days=1)


def test_unknown_secret_finds_nobody(session: Session, user: User) -> None:
    create_personal_token(session, user, "laptop", now=NOW)

    assert find_user_by_secret(session, "abp_wrong", now=NOW) is None


def test_expired_token_finds_nobody(session: Session, user: User) -> None:
    _, secret = create_personal_token(session, user, "laptop", days=1, now=NOW)

    assert find_user_by_secret(session, secret, now=NOW + dt.timedelta(days=2)) is None


def test_token_without_expiry_never_expires(session: Session, user: User) -> None:
    _, secret = create_personal_token(session, user, "laptop", days=None, now=NOW)

    assert find_user_by_secret(session, secret, now=NOW + dt.timedelta(days=9999))


def test_revoked_token_finds_nobody(session: Session, user: User) -> None:
    token, secret = create_personal_token(session, user, "laptop", now=NOW)

    assert revoke_token(session, user, token.id or 0, now=NOW)

    assert find_user_by_secret(session, secret, now=NOW) is None


def test_inactive_user_finds_nobody(session: Session, user: User) -> None:
    _, secret = create_personal_token(session, user, "laptop", now=NOW)
    user.is_active = False
    session.commit()

    assert find_user_by_secret(session, secret, now=NOW) is None


def test_cannot_revoke_another_users_token(
    session: Session, user: User, admin: User
) -> None:
    token, secret = create_personal_token(session, user, "laptop", now=NOW)

    assert not revoke_token(session, admin, token.id or 0, now=NOW)

    assert find_user_by_secret(session, secret, now=NOW) is not None


def test_list_shows_only_own_unrevoked_tokens(
    session: Session, user: User, admin: User
) -> None:
    kept, _ = create_personal_token(session, user, "kept", now=NOW)
    gone, _ = create_personal_token(session, user, "gone", now=NOW)
    create_personal_token(session, admin, "other", now=NOW)
    revoke_token(session, user, gone.id or 0, now=NOW)

    assert [token.id for token in list_tokens(session, user)] == [kept.id]


def test_two_tokens_have_different_secrets(session: Session, user: User) -> None:
    _, first = create_personal_token(session, user, "a", now=NOW)
    _, second = create_personal_token(session, user, "b", now=NOW)

    assert first != second
    assert len(session.exec(select(ApiToken)).all()) == 2
