"""GET /api/v1/recipes: the public recipe list and its occasion filter."""

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Occasion, Recipe, User

from .models.helpers import saved_id

URL = "/api/v1/recipes"


@pytest.fixture
def wigilia(session: Session) -> Occasion:
    wigilia = Occasion(name="Wigilia", slug="wigilia")
    session.add(wigilia)
    session.commit()
    return wigilia


@pytest.fixture
def wielkanoc(session: Session) -> Occasion:
    wielkanoc = Occasion(name="Wielkanoc", slug="wielkanoc")
    session.add(wielkanoc)
    session.commit()
    return wielkanoc


@pytest.fixture
def recipes(
    session: Session, user: User, wigilia: Occasion, wielkanoc: Occasion
) -> None:
    """Titles whose Polish order differs from character-code order, e.g. Ć < Z.

    Sernik is for both occasions, Czekolada for none.
    """
    owner = saved_id(user)
    session.add_all(
        [
            Recipe(title="Żurek", slug="zurek", user_id=owner, occasions=[wigilia]),
            Recipe(title="Ćwikła", slug="cwikla", user_id=owner, occasions=[wigilia]),
            Recipe(
                title="Zupa grzybowa", slug="zupa", user_id=owner, occasions=[wigilia]
            ),
            Recipe(
                title="Mazurek", slug="mazurek", user_id=owner, occasions=[wielkanoc]
            ),
            Recipe(
                title="Sernik",
                slug="sernik",
                user_id=owner,
                occasions=[wigilia, wielkanoc],
            ),
            Recipe(title="Czekolada", slug="czekolada", user_id=owner, occasions=[]),
        ]
    )
    session.commit()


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
    assert titles(response) == [
        "Czekolada",
        "Ćwikła",
        "Mazurek",
        "Sernik",
        "Zupa grzybowa",
        "Żurek",
    ]


@pytest.mark.usefixtures("recipes")
def test_occasion_filter_keeps_only_its_recipes(client: TestClient) -> None:
    response = client.get(URL, params={"occasion": "wielkanoc"})

    assert titles(response) == ["Mazurek", "Sernik"]


@pytest.mark.usefixtures("recipes")
def test_recipe_with_two_occasions_appears_once(client: TestClient) -> None:
    response = client.get(URL, params={"occasion": "wigilia"})

    assert titles(response) == ["Ćwikła", "Sernik", "Zupa grzybowa", "Żurek"]


@pytest.mark.usefixtures("recipes")
def test_unknown_occasion_gives_an_empty_list(client: TestClient) -> None:
    response = client.get(URL, params={"occasion": "dzien-dziecka"})

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.usefixtures("recipes")
def test_recipe_hides_owner_and_timestamps(client: TestClient) -> None:
    recipe = client.get(URL, params={"occasion": "wielkanoc"}).json()[0]

    assert recipe["slug"] == "mazurek"
    assert {"user_id", "created_at", "updated_at"}.isdisjoint(recipe)
