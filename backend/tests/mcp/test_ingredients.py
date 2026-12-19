"""Ingredient tools: what the bridge adds, not the REST rules again."""

from collections.abc import Callable
from typing import Any

from app.models import Ingredient, ShopSection, User

from .helpers import Call


def test_get_ingredients_equals_the_rest_endpoint(
    call: Call, rest_get: Callable[[str], Any], czosnek: Ingredient
) -> None:
    assert call("get_ingredients")["structuredContent"]["result"] == rest_get(
        "/ingredients"
    )


def test_create_ingredient_is_added_for_the_owner_of_the_token(
    call: Call, user: User, warzywa: ShopSection
) -> None:
    result = call(
        "create_ingredient", data={"name": "pietruszka", "section_id": warzywa.id}
    )

    assert result["structuredContent"]["user_id"] == user.id


def test_update_ingredient_keeps_the_section_when_it_is_not_sent(
    call: Call, czosnek: Ingredient
) -> None:
    assert czosnek.section_id is not None

    result = call(
        "update_ingredient", ingredient_id=czosnek.id, data={"name": "czosnek młody"}
    )

    ingredient = result["structuredContent"]
    assert ingredient["name"] == "czosnek młody"
    assert ingredient["section_id"] == czosnek.section_id
