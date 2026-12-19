"""GET /api/v1/recipes/{slug}: one recipe with its lines, tags and occasions."""

from unittest.mock import ANY

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Ingredient, Recipe, RecipeIngredient, User
from tests.helpers import saved_id

URL = "/api/v1/recipes"


@pytest.fixture
def jajecznica(session: Session, user: User) -> Recipe:
    """Lines without a quantity or a unit, and salt not assigned to a shop aisle."""
    jajecznica = Recipe(
        title="Jajecznica",
        slug="jajecznica",
        user_id=saved_id(user),
        ingredient_links=[
            RecipeIngredient(
                ingredient=Ingredient(name="jajka", user_id=saved_id(user)),
                quantity=3,
                position=0,
            ),
            RecipeIngredient(
                ingredient=Ingredient(name="sól", user_id=saved_id(user)),
                note="do smaku",
                position=1,
            ),
        ],
    )
    session.add(jajecznica)
    session.commit()
    session.refresh(jajecznica)
    return jajecznica


def test_recipe_page_shows_recipe_fields(client: TestClient, barszcz: Recipe) -> None:
    """The whole response: a missing or an extra field fails it.

    The nested lists are checked by the tests below.
    """
    response = client.get(f"{URL}/{barszcz.slug}")

    assert response.status_code == 200
    assert response.json() == {
        "id": barszcz.id,
        "user_id": barszcz.user_id,
        "title": "Barszcz czerwony na zakwasie",
        "slug": "barszcz-czerwony-na-zakwasie",
        "description": None,
        "instructions": None,
        "time_minutes": None,
        "servings": 4,
        "image_url": None,
        "image_alt": None,
        "author": None,
        "source_title": "Święta bez pszenicy",
        "source_year": barszcz.source_year,
        "source_url": None,
        "source_page": 147,
        "ingredients": ANY,
        "tags": ANY,
        "occasions": ANY,
    }


def test_recipe_page_shows_ingredient_lines_in_order(
    client: TestClient, barszcz: Recipe, buraki: Ingredient
) -> None:
    """The sub-recipe shows only its slug and title, not its own ingredients."""
    response = client.get(f"{URL}/{barszcz.slug}")

    assert response.status_code == 200
    assert response.json()["ingredients"] == [
        {
            "ingredient": {
                "id": buraki.id,
                "name": "buraki ćwikłowe",
                "section_id": buraki.section_id,
                "user_id": buraki.user_id,
            },
            "sub_recipe": None,
            "quantity": 1500,
            "unit": "g",
            "note": None,
        },
        {
            "ingredient": None,
            "sub_recipe": {"slug": "zakwas-buraczany", "title": "Zakwas buraczany"},
            "quantity": 400,
            "unit": "ml",
            "note": None,
        },
    ]


def test_recipe_page_shows_lines_without_amount_unit_or_aisle(
    client: TestClient, jajecznica: Recipe, user: User
) -> None:
    author = saved_id(user)
    response = client.get(f"{URL}/{jajecznica.slug}")

    assert response.status_code == 200
    assert response.json()["ingredients"] == [
        {
            "ingredient": {
                "id": ANY,
                "name": "jajka",
                "section_id": None,
                "user_id": author,
            },
            "sub_recipe": None,
            "quantity": 3,
            "unit": None,
            "note": None,
        },
        {
            "ingredient": {
                "id": ANY,
                "name": "sól",
                "section_id": None,
                "user_id": author,
            },
            "sub_recipe": None,
            "quantity": None,
            "unit": None,
            "note": "do smaku",
        },
    ]


def test_recipe_page_shows_its_tags(client: TestClient, barszcz: Recipe) -> None:
    response = client.get(f"{URL}/{barszcz.slug}")

    assert response.status_code == 200
    assert [tag["name"] for tag in response.json()["tags"]] == ["bezGlutenu"]


@pytest.mark.usefixtures("recipes")
def test_recipe_page_shows_all_its_occasions(client: TestClient) -> None:
    response = client.get(f"{URL}/sernik")

    assert response.status_code == 200
    assert {occasion["slug"] for occasion in response.json()["occasions"]} == {
        "wigilia",
        "wielkanoc",
    }


@pytest.mark.usefixtures("recipes")
def test_bare_recipe_gives_empty_lists(client: TestClient) -> None:
    response = client.get(f"{URL}/czekolada")

    assert response.status_code == 200
    recipe = response.json()
    assert (recipe["ingredients"], recipe["tags"], recipe["occasions"]) == ([], [], [])


def test_unknown_slug_gives_404(client: TestClient) -> None:
    response = client.get(f"{URL}/pierniczki")

    assert response.status_code == 404
    assert response.json() == {
        "type": "about:blank",
        "title": "Not Found",
        "status": 404,
        "detail": "Recipe with slug pierniczki not found.",
    }


def test_slug_is_case_sensitive(client: TestClient, barszcz: Recipe) -> None:
    """Slugs are stored in lowercase, so an uppercase one finds nothing."""
    response = client.get(f"{URL}/{barszcz.slug.upper()}")

    assert response.status_code == 404
