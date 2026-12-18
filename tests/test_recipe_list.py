"""GET /api/v1/recipes: the public recipe list and its filters."""

import unicodedata

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Ingredient, Occasion, Recipe, RecipeIngredient, Tag, User
from tests.helpers import saved_id

URL = "/api/v1/recipes"

# Every field the front sees, listed by hand: a new field in the response, e.g. an
# owner's e-mail, fails these tests until it is added here on purpose.
LIST_FIELDS = {
    "id",
    "user_id",
    "title",
    "slug",
    "description",
    "instructions",
    "time_minutes",
    "servings",
    "image_url",
    "image_alt",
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
@pytest.mark.parametrize("name", ["occasion", "tag", "ingredient"])
def test_empty_filter_gives_every_recipe(client: TestClient, name: str) -> None:
    """A form with nothing picked sends e.g. ?occasion=, which means no filter."""
    response = client.get(URL, params={name: ""})

    assert response.status_code == 200
    assert titles(response) == EVERY_TITLE


@pytest.mark.usefixtures("recipes")
def test_occasion_filter_is_case_sensitive(client: TestClient) -> None:
    """Slugs are stored in lowercase, so an uppercase one matches nothing."""
    response = client.get(URL, params={"occasion": "Wigilia"})

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.usefixtures("recipes", "barszcz")
def test_tag_filter_keeps_only_its_recipes(client: TestClient) -> None:
    response = client.get(URL, params={"tag": "bezGlutenu"})

    assert response.status_code == 200
    assert titles(response) == ["Barszcz czerwony na zakwasie"]


@pytest.mark.usefixtures("barszcz")
def test_tag_filter_needs_the_exact_name(client: TestClient) -> None:
    """Tags are stored in camelCase, so a lowercase name matches nothing."""
    response = client.get(URL, params={"tag": "bezglutenu"})

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.usefixtures("barszcz")
@pytest.mark.parametrize(
    "typed",
    [
        "buraki ćwikłowe",
        "BURAKI ĆWIKŁOWE",
        "burakićwikłowe",
        " Buraki\tĆwikłowe  ",
        "buraki\u00a0ćwikłowe",
        unicodedata.normalize("NFD", "buraki ćwikłowe"),
    ],
    ids=["as-saved", "uppercase", "no-space", "tab-and-edges", "no-break-space", "nfd"],
)
def test_ingredient_filter_ignores_case_and_whitespace(
    client: TestClient, typed: str
) -> None:
    response = client.get(URL, params={"ingredient": typed})

    assert response.status_code == 200
    assert titles(response) == ["Barszcz czerwony na zakwasie", "Zakwas buraczany"]


@pytest.mark.usefixtures("barszcz")
def test_ingredient_filter_skips_ingredients_of_sub_recipes(
    client: TestClient,
) -> None:
    """Garlic is in the zakwas only; barszcz uses the zakwas but lists no garlic."""
    response = client.get(URL, params={"ingredient": "czosnek"})

    assert response.status_code == 200
    assert titles(response) == ["Zakwas buraczany"]


@pytest.mark.usefixtures("barszcz")
def test_ingredient_filter_needs_the_whole_name(client: TestClient) -> None:
    """The front picks names from GET /ingredients, so a part of one finds nothing."""
    response = client.get(URL, params={"ingredient": "buraki"})

    assert response.status_code == 200
    assert response.json() == []


def test_recipe_with_an_ingredient_in_two_lines_appears_once(
    client: TestClient, session: Session, user: User, buraki: Ingredient
) -> None:
    session.add(
        Recipe(
            title="Ćwikła",
            slug="cwikla",
            user_id=saved_id(user),
            ingredient_links=[
                RecipeIngredient(ingredient=buraki, quantity=500, unit="g", position=0),
                RecipeIngredient(ingredient=buraki, note="do dekoracji", position=1),
            ],
        )
    )
    session.commit()

    response = client.get(URL, params={"ingredient": "buraki ćwikłowe"})

    assert response.status_code == 200
    assert titles(response) == ["Ćwikła"]


def test_tag_filter_accepts_a_name_in_nfd(
    client: TestClient, session: Session, user: User
) -> None:
    session.add(
        Recipe(
            title="Paluszki",
            slug="paluszki",
            user_id=saved_id(user),
            tags=[Tag(name="przekąski", user_id=saved_id(user))],
        )
    )
    session.commit()

    response = client.get(
        URL, params={"tag": unicodedata.normalize("NFD", "przekąski")}
    )

    assert response.status_code == 200
    assert titles(response) == ["Paluszki"]


@pytest.mark.usefixtures("recipes")
def test_filters_narrow_each_other(
    client: TestClient,
    session: Session,
    barszcz: Recipe,
    zakwas: Recipe,
    wigilia: Occasion,
) -> None:
    """Neither filter may replace the other: only barszcz passes both.

    Wigilia has untagged recipes, and zakwas has the tag without Wigilia.
    """
    barszcz.occasions = [wigilia]
    zakwas.tags = list(barszcz.tags)
    session.add_all([barszcz, zakwas])
    session.commit()

    response = client.get(URL, params={"occasion": "wigilia", "tag": "bezGlutenu"})

    assert response.status_code == 200
    assert titles(response) == ["Barszcz czerwony na zakwasie"]


@pytest.mark.usefixtures("barszcz")
def test_filters_combine_with_and(client: TestClient) -> None:
    """Barszcz has the tag and zakwas has garlic, but no recipe has both."""
    response = client.get(URL, params={"tag": "bezGlutenu", "ingredient": "czosnek"})

    assert response.status_code == 200
    assert response.json() == []
