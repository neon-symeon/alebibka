"""Shared data and helpers for model tests; fixtures live in conftest.py."""

import datetime as dt

from app.models import User

# Required fields for building a model with model_validate; tests add their own field.
RECIPE = {"title": "Barszcz", "slug": "barszcz", "user_id": 1}
LINE = {"recipe_id": 1, "ingredient_id": 1}
SHOP_SECTION = {"name": "warzywa"}
OCCASION = {"name": "Wigilia", "slug": "wigilia"}
TAG = {"name": "bezGlutenu"}
USER = {"email": "ola@example.com", "name": "Ola", "google_sub": "1"}


def saved_id(user: User) -> int:
    """The id of a user already in the database; its type is int | None until saved."""
    assert user.id is not None, f"{user!r} has not been saved yet"
    return user.id


class FrozenClock:
    """Stands in for datetime in app.models.clock; tests move .moment by hand."""

    def __init__(self, moment: dt.datetime) -> None:
        self.moment = moment
