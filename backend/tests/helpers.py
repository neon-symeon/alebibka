"""Helpers shared by every test package."""

from app.models import User


def saved_id(user: User) -> int:
    """The id of a user already in the database; its type is int | None until saved."""
    assert user.id is not None, f"{user!r} has not been saved yet"
    return user.id
