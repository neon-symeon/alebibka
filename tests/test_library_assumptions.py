"""Assumptions about third-party libraries that the application design relies on.

These tests check library behaviour, not our code. Each one pins down a fact the
design depends on, so a dependency upgrade that changes it fails here, with a clear
name, instead of somewhere deep in the API tests.
"""

import pytest
from pydantic import ValidationError

from app.models import Tag


def test_sqlmodel_table_constructor_skips_validation() -> None:
    """SQLModel table models validate only through model_validate.

    Text rules (camelCase tags, slugs, empty text as None) live in Pydantic types,
    so every write path must build table models with Model.model_validate(data).
    If this test fails, SQLModel started validating in the constructor: the rule
    still holds, but this note and the service code can be simplified.
    """
    assert Tag(name="  ", user_id=1).name == "  "  # constructor: stored as given

    with pytest.raises(ValidationError):
        Tag.model_validate({"name": "  ", "user_id": 1})  # model_validate: rejected
