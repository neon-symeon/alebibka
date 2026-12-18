"""POST, PATCH and DELETE /api/v1/ingredients, and GET of one ingredient.

Anyone signed in adds an ingredient and becomes its author; only the author or an
admin changes or deletes it.
"""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Ingredient, ShopSection, User
from app.schemas import IngredientCreate
from app.services import ConflictError, create_ingredient
from tests.helpers import saved_id

URL = "/api/v1/ingredients"

SignIn = Callable[[User], None]


@pytest.fixture
def grzesiek(session: Session) -> User:
    """A signed-in user who is neither the author of buraki nor an admin."""
    grzesiek = User(
        email="grzesiek@example.com", name="Grzesiek", google_sub="google-sub-grzesiek"
    )
    session.add(grzesiek)
    session.commit()
    session.refresh(grzesiek)

    return grzesiek


# --- who may write ---


@pytest.mark.parametrize(
    ("method", "path"),
    [("post", ""), ("patch", "/1"), ("delete", "/1")],
    ids=["post", "patch", "delete"],
)
def test_writing_without_signing_in_is_401(
    client: TestClient, method: str, path: str
) -> None:
    response = client.request(method, URL + path, json={"name": "marchew"})

    assert response.status_code == 401


def test_changing_someone_elses_ingredient_is_403(
    client: TestClient, sign_in_as: SignIn, grzesiek: User, buraki: Ingredient
) -> None:
    sign_in_as(grzesiek)

    response = client.patch(f"{URL}/{buraki.id}", json={"name": "buraki Grześka"})

    assert response.status_code == 403
    assert client.get(f"{URL}/{buraki.id}").json()["name"] == "buraki ćwikłowe"


def test_deleting_someone_elses_ingredient_is_403(
    client: TestClient, sign_in_as: SignIn, grzesiek: User, buraki: Ingredient
) -> None:
    sign_in_as(grzesiek)

    response = client.delete(f"{URL}/{buraki.id}")

    assert response.status_code == 403
    assert client.get(f"{URL}/{buraki.id}").status_code == 200


# --- GET one ---


def test_one_ingredient_by_id(
    client: TestClient, user: User, warzywa: ShopSection, buraki: Ingredient
) -> None:
    response = client.get(f"{URL}/{buraki.id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": buraki.id,
        "name": "buraki ćwikłowe",
        "section_id": warzywa.id,
        "user_id": saved_id(user),
    }


def test_unknown_ingredient_is_404(client: TestClient, buraki: Ingredient) -> None:
    assert buraki.id is not None
    response = client.get(f"{URL}/{buraki.id + 1}")

    assert response.status_code == 404


# --- POST ---


def test_user_adds_an_ingredient_and_becomes_its_author(
    client: TestClient, sign_in_as: SignIn, user: User, warzywa: ShopSection
) -> None:
    """A user_id sent by the client is ignored: the author is who is signed in."""
    sign_in_as(user)

    response = client.post(
        URL, json={"name": " marchew ", "section_id": warzywa.id, "user_id": 999999}
    )

    assert response.status_code == 201
    body = response.json()
    assert body == {
        "id": body["id"],
        "name": "marchew",
        "section_id": warzywa.id,
        "user_id": saved_id(user),
    }
    assert response.headers["Location"] == f"{URL}/{body['id']}"
    assert client.get(response.headers["Location"]).json() == body


def test_adding_an_ingredient_without_a_section_works(
    client: TestClient, sign_in_as: SignIn, user: User
) -> None:
    sign_in_as(user)

    response = client.post(URL, json={"name": "sól"})

    assert response.status_code == 201
    assert response.json()["section_id"] is None


@pytest.mark.parametrize(
    "name", ["buraki ćwikłowe", "Buraki Ćwikłowe", "burakićwikłowe", "BURAKI  ĆWIKŁOWE"]
)
def test_adding_a_taken_name_is_409(
    client: TestClient, sign_in_as: SignIn, user: User, buraki: Ingredient, name: str
) -> None:
    """Letter case and spaces aside, as in uq_ingredients_name_squeezed."""
    sign_in_as(user)

    response = client.post(URL, json={"name": name})

    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]


def test_adding_with_an_unknown_section_is_422(
    client: TestClient, sign_in_as: SignIn, user: User, warzywa: ShopSection
) -> None:
    assert warzywa.id is not None
    sign_in_as(user)

    response = client.post(URL, json={"name": "marchew", "section_id": warzywa.id + 1})

    assert response.status_code == 422
    assert str(warzywa.id + 1) in response.json()["detail"]
    assert client.get(URL).json() == []


@pytest.mark.parametrize(
    "body",
    [{}, {"name": ""}, {"name": "   "}, {"name": "x" * 256}],
    ids=["no-name", "empty", "spaces", "too-long"],
)
def test_adding_invalid_data_is_422(
    client: TestClient, sign_in_as: SignIn, user: User, body: dict
) -> None:
    sign_in_as(user)

    response = client.post(URL, json=body)

    assert response.status_code == 422


# --- PATCH ---


def test_author_renames_an_ingredient(
    client: TestClient, sign_in_as: SignIn, user: User, buraki: Ingredient
) -> None:
    sign_in_as(user)

    response = client.patch(f"{URL}/{buraki.id}", json={"name": "buraki"})

    assert response.status_code == 200
    assert response.json()["name"] == "buraki"
    assert response.json()["section_id"] == buraki.section_id


def test_admin_changes_someone_elses_ingredient_and_the_author_stays(
    client: TestClient,
    sign_in_as: SignIn,
    admin: User,
    user: User,
    buraki: Ingredient,
) -> None:
    sign_in_as(admin)

    response = client.patch(f"{URL}/{buraki.id}", json={"name": "buraki"})

    assert response.status_code == 200
    assert response.json()["user_id"] == saved_id(user)


def test_null_section_takes_an_ingredient_out_of_its_section(
    client: TestClient, sign_in_as: SignIn, user: User, buraki: Ingredient
) -> None:
    sign_in_as(user)

    response = client.patch(f"{URL}/{buraki.id}", json={"section_id": None})

    assert response.status_code == 200
    assert response.json()["section_id"] is None
    assert response.json()["name"] == "buraki ćwikłowe"


def test_renaming_to_a_taken_name_is_409(
    client: TestClient,
    sign_in_as: SignIn,
    user: User,
    buraki: Ingredient,
    czosnek: Ingredient,
) -> None:
    sign_in_as(user)

    response = client.patch(f"{URL}/{czosnek.id}", json={"name": "Buraki ćwikłowe"})

    assert response.status_code == 409
    assert client.get(f"{URL}/{czosnek.id}").json()["name"] == "czosnek"


def test_renaming_an_ingredient_to_its_own_name_in_other_case_works(
    client: TestClient, sign_in_as: SignIn, user: User, buraki: Ingredient
) -> None:
    sign_in_as(user)

    response = client.patch(f"{URL}/{buraki.id}", json={"name": "Buraki ćwikłowe"})

    assert response.status_code == 200
    assert response.json()["name"] == "Buraki ćwikłowe"


def test_moving_to_an_unknown_section_is_422(
    client: TestClient,
    sign_in_as: SignIn,
    user: User,
    warzywa: ShopSection,
    buraki: Ingredient,
) -> None:
    assert warzywa.id is not None
    sign_in_as(user)

    response = client.patch(f"{URL}/{buraki.id}", json={"section_id": warzywa.id + 1})

    assert response.status_code == 422
    assert client.get(f"{URL}/{buraki.id}").json()["section_id"] == warzywa.id


@pytest.mark.parametrize(
    "body",
    [{}, {"name": None}, {"name": ""}],
    ids=["empty-body", "null-name", "empty-name"],
)
def test_changing_with_invalid_data_is_422(
    client: TestClient, sign_in_as: SignIn, user: User, buraki: Ingredient, body: dict
) -> None:
    sign_in_as(user)

    response = client.patch(f"{URL}/{buraki.id}", json=body)

    assert response.status_code == 422


def test_changing_an_unknown_ingredient_is_404(
    client: TestClient, sign_in_as: SignIn, user: User, buraki: Ingredient
) -> None:
    assert buraki.id is not None
    sign_in_as(user)

    response = client.patch(f"{URL}/{buraki.id + 1}", json={"name": "marchew"})

    assert response.status_code == 404


# --- DELETE ---


def test_author_deletes_an_unused_ingredient(
    client: TestClient, sign_in_as: SignIn, user: User, buraki: Ingredient
) -> None:
    sign_in_as(user)

    response = client.delete(f"{URL}/{buraki.id}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"{URL}/{buraki.id}").status_code == 404


def test_admin_deletes_someone_elses_ingredient(
    client: TestClient, sign_in_as: SignIn, admin: User, buraki: Ingredient
) -> None:
    sign_in_as(admin)

    response = client.delete(f"{URL}/{buraki.id}")

    assert response.status_code == 204


@pytest.mark.usefixtures("barszcz")
def test_deleting_an_ingredient_used_in_a_recipe_is_409_for_its_author_too(
    client: TestClient, sign_in_as: SignIn, user: User, buraki: Ingredient
) -> None:
    sign_in_as(user)

    response = client.delete(f"{URL}/{buraki.id}")

    assert response.status_code == 409
    assert "used in a recipe" in response.json()["detail"]
    assert client.get(f"{URL}/{buraki.id}").status_code == 200


def test_deleting_an_unknown_ingredient_is_404(
    client: TestClient, sign_in_as: SignIn, user: User, buraki: Ingredient
) -> None:
    assert buraki.id is not None
    sign_in_as(user)

    response = client.delete(f"{URL}/{buraki.id + 1}")

    assert response.status_code == 404


# --- the service after a conflict ---


@pytest.mark.usefixtures("buraki")
def test_session_works_after_a_conflict(session: Session, user: User) -> None:
    """The service rolls back, so the same session can write again.

    Through the client this cannot fail: every request gets a fresh session.
    """
    with pytest.raises(ConflictError):
        create_ingredient(session, IngredientCreate(name="Buraki ćwikłowe"), user)

    marchew = create_ingredient(session, IngredientCreate(name="marchew"), user)

    assert marchew.id is not None
