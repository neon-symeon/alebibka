"""Recipe tools: what the bridge adds to the REST tests, not the REST rules again."""

from collections.abc import Callable
from typing import Any

from app.models import Ingredient, Recipe, User

from .helpers import Call, error_text

NEW_RECIPE = {
    "title": "Kisiel żurawinowy",
    "ingredients": [{"sub_recipe": "zakwas-buraczany", "quantity": 1, "unit": "szt"}],
}


def test_get_recipes_equals_the_rest_endpoint(
    call: Call, rest_get: Callable[[str], Any], zakwas: Recipe
) -> None:
    assert call("get_recipes")["structuredContent"]["result"] == rest_get("/recipes")
    assert rest_get("/recipes") != []


def test_get_recipes_combines_the_filters(
    call: Call, zakwas: Recipe, czosnek: Ingredient, buraki: Ingredient
) -> None:
    """Two recipes have garlic, one has the tag: both filters leave only that one."""
    line = {"ingredient_id": czosnek.id, "quantity": 1, "unit": "szt"}
    recipe = {"title": "Barszcz", "tags": ["a"], "ingredients": [line]}
    call("create_recipe", data=recipe)

    def slugs(**filters: str) -> list[str]:
        rows = call("get_recipes", **filters)["structuredContent"]["result"]
        return [row["slug"] for row in rows]

    assert slugs(ingredient="czosnek") == ["barszcz", "zakwas-buraczany"]
    assert slugs(tag="a") == ["barszcz"]
    assert slugs(tag="a", ingredient="czosnek") == ["barszcz"]
    assert slugs(tag="a", ingredient="buraki ćwikłowe") == []


def test_get_recipe_equals_the_rest_endpoint(
    call: Call, rest_get: Callable[[str], Any], zakwas: Recipe
) -> None:
    recipe = call("get_recipe", slug="zakwas-buraczany")["structuredContent"]

    assert recipe == rest_get("/recipes/zakwas-buraczany")


def test_create_recipe_is_added_for_the_owner_of_the_token(
    call: Call, user: User, zakwas: Recipe
) -> None:
    recipe = call("create_recipe", data=NEW_RECIPE)["structuredContent"]

    assert recipe["user_id"] == user.id
    assert recipe["ingredients"][0]["sub_recipe"]["slug"] == "zakwas-buraczany"


def test_a_bad_recipe_is_refused_by_the_schema_with_the_reason(
    call: Call, buraki: Ingredient
) -> None:
    line = {"ingredient_id": buraki.id, "sub_recipe": "x"}

    text = error_text(
        call("create_recipe", data={"title": "Zły", "ingredients": [line]})
    )

    assert "exactly one of ingredient_id and sub_recipe" in text


def test_a_422_of_the_api_reaches_the_agent(call: Call) -> None:
    """The model passes; the service refuses an unknown occasion, with the slug."""
    result = call("create_recipe", data={"title": "Zupa", "occasions": ["nie-ma"]})

    text = error_text(result)
    assert "422" in text
    assert "nie-ma" in text


def test_update_recipe_changes_only_the_fields_sent(call: Call, zakwas: Recipe) -> None:
    recipe = call("update_recipe", slug="zakwas-buraczany", data={"servings": 6})[
        "structuredContent"
    ]

    assert recipe["servings"] == 6
    assert recipe["title"] == "Zakwas buraczany"
    assert len(recipe["ingredients"]) == 2


def test_someone_elses_recipe_is_not_theirs_to_change_or_delete(
    other_call: Call, zakwas: Recipe
) -> None:
    update = other_call("update_recipe", slug=zakwas.slug, data={"servings": 2})
    delete = other_call("delete_recipe", slug=zakwas.slug)

    assert "403" in error_text(update)
    assert "403" in error_text(delete)


def test_delete_with_an_empty_slug_does_not_pretend_to_delete(
    call: Call, zakwas: Recipe
) -> None:
    result = call("delete_recipe", slug="")

    assert "not a valid identifier" in error_text(result)
    assert call("get_recipe", slug="zakwas-buraczany")["isError"] is False


def test_delete_recipe_answers_deleted(call: Call, zakwas: Recipe) -> None:
    assert call("delete_recipe", slug="zakwas-buraczany")["structuredContent"] == {
        "deleted": True
    }
    assert call("get_recipe", slug="zakwas-buraczany")["isError"] is True
