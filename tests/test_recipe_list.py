"""GET /api/v1/recipes: the public recipe list and its occasion filter."""

import httpx2
import pytest
from fastapi.testclient import TestClient

URL = "/api/v1/recipes"

# Every field the front sees, listed by hand: a new field in the response, e.g. an
# owner's e-mail, fails these tests until it is added here on purpose.
LIST_FIELDS = {
    "id",
    "title",
    "slug",
    "description",
    "instructions",
    "time_minutes",
    "servings",
    "image_url",
    "author",
    "source_title",
    "source_year",
    "source_url",
    "source_page",
}

EVERY_TITLE = ["Czekolada", "Ćwikła", "Mazurek", "Sernik", "Zupa grzybowa", "Żurek"]


def titles(response: httpx2.Response) -> list[str]:
    return [recipe["title"] for recipe in response.json()]


def test_no_recipes_gives_an_empty_list(client: TestClient) -> None:
    response = client.get(URL)

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.usefixtures("recipes")
def test_list_is_sorted_in_polish_order(client: TestClient) -> None:
    response = client.get(URL)

    assert response.status_code == 200
    assert titles(response) == EVERY_TITLE


@pytest.mark.usefixtures("recipes")
def test_list_shows_only_public_fields(client: TestClient) -> None:
    response = client.get(URL)

    assert response.status_code == 200
    recipes = response.json()
    assert recipes
    assert all(recipe.keys() == LIST_FIELDS for recipe in recipes)


@pytest.mark.usefixtures("recipes")
def test_occasion_filter_keeps_only_its_recipes(client: TestClient) -> None:
    response = client.get(URL, params={"occasion": "wielkanoc"})

    assert response.status_code == 200
    assert titles(response) == ["Mazurek", "Sernik"]


@pytest.mark.usefixtures("recipes")
def test_recipe_with_two_occasions_appears_once(client: TestClient) -> None:
    response = client.get(URL, params={"occasion": "wigilia"})

    assert response.status_code == 200
    assert titles(response) == ["Ćwikła", "Sernik", "Zupa grzybowa", "Żurek"]


@pytest.mark.usefixtures("recipes")
def test_unknown_occasion_gives_an_empty_list(client: TestClient) -> None:
    response = client.get(URL, params={"occasion": "dzien-dziecka"})

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.usefixtures("recipes")
def test_empty_occasion_gives_every_recipe(client: TestClient) -> None:
    """A form with no occasion picked sends ?occasion=, which means no filter."""
    response = client.get(URL, params={"occasion": ""})

    assert response.status_code == 200
    assert titles(response) == EVERY_TITLE


@pytest.mark.usefixtures("recipes")
def test_occasion_filter_is_case_sensitive(client: TestClient) -> None:
    """Slugs are stored in lowercase, so an uppercase one matches nothing."""
    response = client.get(URL, params={"occasion": "Wigilia"})

    assert response.status_code == 200
    assert response.json() == []
