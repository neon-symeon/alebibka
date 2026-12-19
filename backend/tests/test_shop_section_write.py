"""POST, PATCH and DELETE /api/v1/shop-sections, and GET of one section: admins only."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Ingredient, ShopSection, User
from app.schemas import ShopSectionCreate
from app.services import ConflictError, create_shop_section

URL = "/api/v1/shop-sections"

SignIn = Callable[[User], None]


# --- who may write ---


@pytest.mark.parametrize(
    ("method", "path"),
    [("post", ""), ("patch", "/1"), ("delete", "/1")],
    ids=["post", "patch", "delete"],
)
def test_writing_without_signing_in_is_401(
    client: TestClient, method: str, path: str
) -> None:
    response = client.request(method, URL + path, json={"name": "napoje"})

    assert response.status_code == 401


def test_adding_as_a_user_who_is_not_an_admin_is_403(
    client: TestClient, sign_in_as: SignIn, user: User
) -> None:
    sign_in_as(user)

    response = client.post(URL, json={"name": "napoje"})

    assert response.status_code == 403
    assert client.get(URL).json() == []


def test_changing_as_a_user_who_is_not_an_admin_is_403(
    client: TestClient, sign_in_as: SignIn, user: User, warzywa: ShopSection
) -> None:
    sign_in_as(user)

    response = client.patch(f"{URL}/{warzywa.id}", json={"name": "owoce"})

    assert response.status_code == 403
    assert client.get(f"{URL}/{warzywa.id}").json()["name"] == "warzywa"


def test_deleting_as_a_user_who_is_not_an_admin_is_403(
    client: TestClient, sign_in_as: SignIn, user: User, warzywa: ShopSection
) -> None:
    sign_in_as(user)

    response = client.delete(f"{URL}/{warzywa.id}")

    assert response.status_code == 403
    assert client.get(f"{URL}/{warzywa.id}").status_code == 200


# --- GET one ---


def test_one_section_by_id(client: TestClient, warzywa: ShopSection) -> None:
    response = client.get(f"{URL}/{warzywa.id}")

    assert response.status_code == 200
    assert response.json() == {"id": warzywa.id, "name": "warzywa", "position": 0}


def test_unknown_section_is_404(client: TestClient, warzywa: ShopSection) -> None:
    assert warzywa.id is not None
    response = client.get(f"{URL}/{warzywa.id + 1}")

    assert response.status_code == 404


# --- POST ---


def test_admin_adds_a_section(
    client: TestClient, sign_in_as: SignIn, admin: User
) -> None:
    sign_in_as(admin)

    response = client.post(URL, json={"name": " napoje ", "position": 3})

    assert response.status_code == 201
    body = response.json()
    assert body == {"id": body["id"], "name": "napoje", "position": 3}
    assert response.headers["Location"] == f"{URL}/{body['id']}"
    assert client.get(response.headers["Location"]).json() == body


@pytest.mark.parametrize("name", ["warzywa", "Warzywa", "WARZYWA"])
def test_adding_a_taken_name_in_any_case_is_409(
    client: TestClient,
    sign_in_as: SignIn,
    admin: User,
    warzywa: ShopSection,
    name: str,
) -> None:
    sign_in_as(admin)

    response = client.post(URL, json={"name": name})

    assert response.status_code == 409
    assert "warzywa" in response.json()["detail"].lower()


@pytest.mark.parametrize(
    "body",
    [{}, {"name": ""}, {"name": "   "}, {"name": "napoje", "position": -1}],
    ids=["no-name", "empty", "spaces", "negative-position"],
)
def test_adding_invalid_data_is_422(
    client: TestClient, sign_in_as: SignIn, admin: User, body: dict
) -> None:
    sign_in_as(admin)

    response = client.post(URL, json=body)

    assert response.status_code == 422


# --- PATCH ---


def test_admin_renames_a_section(
    client: TestClient, sign_in_as: SignIn, admin: User, warzywa: ShopSection
) -> None:
    sign_in_as(admin)

    response = client.patch(f"{URL}/{warzywa.id}", json={"name": "warzywa i owoce"})

    assert response.status_code == 200
    assert response.json() == {
        "id": warzywa.id,
        "name": "warzywa i owoce",
        "position": 0,
    }


def test_admin_moves_a_section_without_renaming_it(
    client: TestClient, sign_in_as: SignIn, admin: User, warzywa: ShopSection
) -> None:
    sign_in_as(admin)

    response = client.patch(f"{URL}/{warzywa.id}", json={"position": 5})

    assert response.status_code == 200
    assert response.json()["name"] == "warzywa"
    assert response.json()["position"] == 5


def test_renaming_to_a_taken_name_is_409(
    client: TestClient,
    session: Session,
    sign_in_as: SignIn,
    admin: User,
    warzywa: ShopSection,
) -> None:
    napoje = ShopSection(name="napoje")
    session.add(napoje)
    session.commit()
    sign_in_as(admin)

    response = client.patch(f"{URL}/{napoje.id}", json={"name": "Warzywa"})

    assert response.status_code == 409
    assert client.get(f"{URL}/{napoje.id}").json()["name"] == "napoje"


def test_renaming_a_section_to_its_own_name_in_other_case_works(
    client: TestClient, sign_in_as: SignIn, admin: User, warzywa: ShopSection
) -> None:
    sign_in_as(admin)

    response = client.patch(f"{URL}/{warzywa.id}", json={"name": "Warzywa"})

    assert response.status_code == 200
    assert response.json()["name"] == "Warzywa"


@pytest.mark.parametrize(
    "body",
    [{}, {"name": None}, {"position": None}, {"name": ""}],
    ids=["empty-body", "null-name", "null-position", "empty-name"],
)
def test_changing_with_invalid_data_is_422(
    client: TestClient,
    sign_in_as: SignIn,
    admin: User,
    warzywa: ShopSection,
    body: dict,
) -> None:
    sign_in_as(admin)

    response = client.patch(f"{URL}/{warzywa.id}", json=body)

    assert response.status_code == 422


def test_changing_an_unknown_section_is_404(
    client: TestClient, sign_in_as: SignIn, admin: User, warzywa: ShopSection
) -> None:
    assert warzywa.id is not None
    sign_in_as(admin)

    response = client.patch(f"{URL}/{warzywa.id + 1}", json={"name": "napoje"})

    assert response.status_code == 404


# --- DELETE ---


def test_admin_deletes_an_unused_section(
    client: TestClient, sign_in_as: SignIn, admin: User, warzywa: ShopSection
) -> None:
    sign_in_as(admin)

    response = client.delete(f"{URL}/{warzywa.id}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"{URL}/{warzywa.id}").status_code == 404


def test_deleting_a_section_with_ingredients_is_409(
    client: TestClient,
    sign_in_as: SignIn,
    admin: User,
    warzywa: ShopSection,
    buraki: Ingredient,
) -> None:
    sign_in_as(admin)

    response = client.delete(f"{URL}/{warzywa.id}")

    assert response.status_code == 409
    assert client.get(f"{URL}/{warzywa.id}").status_code == 200


def test_deleting_an_unknown_section_is_404(
    client: TestClient, sign_in_as: SignIn, admin: User, warzywa: ShopSection
) -> None:
    assert warzywa.id is not None
    sign_in_as(admin)

    response = client.delete(f"{URL}/{warzywa.id + 1}")

    assert response.status_code == 404


# --- the service after a conflict ---


@pytest.mark.usefixtures("warzywa")
def test_session_works_after_a_conflict(session: Session) -> None:
    """The service rolls back, so the same session can write again.

    Through the client this cannot fail: every request gets a fresh session. A
    caller that keeps the session after ConflictError, e.g. an import, needs it.
    """
    with pytest.raises(ConflictError):
        create_shop_section(session, ShopSectionCreate(name="Warzywa"))

    napoje = create_shop_section(session, ShopSectionCreate(name="napoje"))

    assert napoje.id is not None
