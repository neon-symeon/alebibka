"""GET /api/v1/ingredients, /tags, /occasions, /shop-sections: the public lists."""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Ingredient, Occasion, ShopSection, Tag, User
from tests.helpers import saved_id

LIST_URLS = [
    "/api/v1/ingredients",
    "/api/v1/tags",
    "/api/v1/occasions",
    "/api/v1/shop-sections",
]


@pytest.mark.parametrize("url", LIST_URLS)
def test_no_rows_give_an_empty_list(client: TestClient, url: str) -> None:
    response = client.get(url)

    assert response.status_code == 200
    assert response.json() == []


def test_ingredients_are_sorted_in_polish_order(
    client: TestClient, session: Session, user: User
) -> None:
    # by character code "zakwas" < "ćwikła" < "żurawina"; in Polish ć < z < ż
    session.add_all(
        [
            Ingredient(name="żurawina", user_id=saved_id(user)),
            Ingredient(name="ćwikła", user_id=saved_id(user)),
            Ingredient(name="zakwas", user_id=saved_id(user)),
        ]
    )
    session.commit()

    response = client.get("/api/v1/ingredients")

    assert response.status_code == 200
    assert [row["name"] for row in response.json()] == ["ćwikła", "zakwas", "żurawina"]


def test_ingredient_shows_its_section(
    client: TestClient, buraki: Ingredient, warzywa: ShopSection
) -> None:
    response = client.get("/api/v1/ingredients")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": buraki.id,
            "name": "buraki ćwikłowe",
            "section_id": warzywa.id,
            "user_id": buraki.user_id,
        }
    ]


def test_tags_are_sorted_in_polish_order(
    client: TestClient, session: Session, user: User
) -> None:
    owner = saved_id(user)
    session.add_all(
        [
            Tag(name="żytnie", user_id=owner),
            Tag(name="ćwiczenie", user_id=owner),
            Tag(name="zupa", user_id=owner),
        ]
    )
    session.commit()

    response = client.get("/api/v1/tags")

    assert response.status_code == 200
    assert [row["name"] for row in response.json()] == ["ćwiczenie", "zupa", "żytnie"]


@pytest.mark.usefixtures("wielkanoc", "wigilia")
def test_occasions_are_sorted_in_polish_order(
    client: TestClient, session: Session
) -> None:
    # "Środa" > "Wigilia" by character code; in Polish Ś comes before W
    session.add(Occasion(name="Środa Popielcowa", slug="sroda-popielcowa"))
    session.commit()

    response = client.get("/api/v1/occasions")

    assert response.status_code == 200
    assert [(row["name"], row["slug"]) for row in response.json()] == [
        ("Środa Popielcowa", "sroda-popielcowa"),
        ("Wielkanoc", "wielkanoc"),
        ("Wigilia", "wigilia"),
    ]


def test_occasions_sort_by_position_then_polish_name(
    client: TestClient, session: Session
) -> None:
    """By the calendar once an admin sets positions; a tie goes by Polish name.

    Without the position Boże Narodzenie would come first; by character code
    "Środa" would come after "Wielkanoc".
    """
    session.add_all(
        [
            Occasion(name="Wielkanoc", slug="wielkanoc", position=2),
            Occasion(name="Środa Popielcowa", slug="sroda-popielcowa", position=2),
            Occasion(name="Boże Narodzenie", slug="boze-narodzenie", position=1),
            Occasion(name="Wigilia", slug="wigilia", position=0),
        ]
    )
    session.commit()

    response = client.get("/api/v1/occasions")

    assert response.status_code == 200
    assert [(row["name"], row["position"]) for row in response.json()] == [
        ("Wigilia", 0),
        ("Boże Narodzenie", 1),
        ("Środa Popielcowa", 2),
        ("Wielkanoc", 2),
    ]


def test_shop_sections_sort_by_position_then_polish_name(
    client: TestClient, session: Session
) -> None:
    # "wypieki" < "wędliny" by character code, the other way round in Polish
    session.add_all(
        [
            ShopSection(name="wypieki"),
            ShopSection(name="wędliny"),
            ShopSection(name="napoje", position=2),
            ShopSection(name="warzywa", position=1),
        ]
    )
    session.commit()

    response = client.get("/api/v1/shop-sections")

    assert response.status_code == 200
    assert [(row["name"], row["position"]) for row in response.json()] == [
        ("wędliny", 0),
        ("wypieki", 0),
        ("warzywa", 1),
        ("napoje", 2),
    ]
