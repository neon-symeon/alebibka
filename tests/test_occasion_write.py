"""POST, PATCH and DELETE /api/v1/occasions, merging, and GET of one occasion.

Admins only. The slug is made from the name and changes only when sent; two
occasions cannot differ only by letter case, spaces, dashes or Polish letters.
"""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.models import Occasion, Recipe, RecipeOccasion, User
from app.schemas import OccasionCreate
from app.services import ConflictError, create_occasion

URL = "/api/v1/occasions"

SignIn = Callable[[User], None]


def public(occasion: Occasion) -> dict:
    return {
        "id": occasion.id,
        "name": occasion.name,
        "slug": occasion.slug,
        "position": occasion.position,
    }


# --- who may write ---


@pytest.mark.parametrize(
    ("method", "path"),
    [("post", ""), ("patch", "/1"), ("delete", "/1"), ("post", "/1/merge")],
    ids=["post", "patch", "delete", "merge"],
)
def test_writing_without_signing_in_is_401(
    client: TestClient, method: str, path: str
) -> None:
    response = client.request(method, URL + path, json={"name": "Sylwester"})

    assert response.status_code == 401


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("post", "", {"name": "Sylwester"}),
        ("patch", "/{id}", {"name": "Wieczerza"}),
        ("delete", "/{id}", None),
        ("post", "/{id}/merge", {"into_id": 1}),
    ],
    ids=["post", "patch", "delete", "merge"],
)
def test_writing_as_a_user_who_is_not_an_admin_is_403(
    client: TestClient,
    sign_in_as: SignIn,
    user: User,
    wigilia: Occasion,
    method: str,
    path: str,
    body: dict | None,
) -> None:
    sign_in_as(user)

    response = client.request(method, URL + path.format(id=wigilia.id), json=body)

    assert response.status_code == 403
    assert client.get(URL).json() == [public(wigilia)]


# --- GET one ---


def test_one_occasion_by_id(client: TestClient, wigilia: Occasion) -> None:
    response = client.get(f"{URL}/{wigilia.id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": wigilia.id,
        "name": "Wigilia",
        "slug": "wigilia",
        "position": 0,
    }


def test_unknown_occasion_is_404(client: TestClient, wigilia: Occasion) -> None:
    assert wigilia.id is not None
    response = client.get(f"{URL}/{wigilia.id + 1}")

    assert response.status_code == 404


# --- POST ---


def test_admin_adds_an_occasion_with_a_slug_from_its_name(
    client: TestClient, sign_in_as: SignIn, admin: User
) -> None:
    sign_in_as(admin)

    response = client.post(URL, json={"name": " Boże Narodzenie ", "position": 1})

    assert response.status_code == 201
    body = response.json()
    assert body == {
        "id": body["id"],
        "name": "Boże Narodzenie",
        "slug": "boze-narodzenie",
        "position": 1,
    }
    assert response.headers["Location"] == f"{URL}/{body['id']}"
    assert client.get(response.headers["Location"]).json() == body


@pytest.mark.parametrize(
    "name",
    ["Boże Narodzenie", "boże narodzenie", "BOŻE  NARODZENIE", "Boże-Narodzenie"],
)
def test_adding_a_name_taken_in_case_spaces_or_dashes_is_409(
    client: TestClient, sign_in_as: SignIn, admin: User, name: str
) -> None:
    sign_in_as(admin)
    client.post(URL, json={"name": "Boże Narodzenie"})

    response = client.post(URL, json={"name": name})

    assert response.status_code == 409
    assert len(client.get(URL).json()) == 1


def test_adding_a_name_differing_only_in_polish_letters_is_409(
    client: TestClient, sign_in_as: SignIn, admin: User
) -> None:
    """The names differ ("ż"), the slugs do not: both are boze-narodzenie."""
    sign_in_as(admin)
    client.post(URL, json={"name": "Boże Narodzenie"})

    response = client.post(URL, json={"name": "bozenarodzenie"})

    assert response.status_code == 409
    assert "/okazje/bozenarodzenie" in response.json()["detail"]


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"name": ""},
        {"name": "   "},
        {"name": "Πάσχα"},
        {"name": "x" * 101},
        {"name": "Sylwester", "position": -1},
        {"name": "Sylwester", "slug": "sylwester"},
    ],
    ids=["no-name", "empty", "spaces", "no-latin", "too-long", "negative", "slug"],
)
def test_adding_invalid_data_is_422(
    client: TestClient, sign_in_as: SignIn, admin: User, body: dict
) -> None:
    sign_in_as(admin)

    response = client.post(URL, json=body)

    assert response.status_code == 422
    assert client.get(URL).json() == []


# --- PATCH ---


def test_renaming_keeps_the_slug(
    client: TestClient, sign_in_as: SignIn, admin: User, wigilia: Occasion
) -> None:
    """/okazje/wigilia keeps working after a typo fix or a new name."""
    sign_in_as(admin)

    response = client.patch(f"{URL}/{wigilia.id}", json={"name": "Wieczerza"})

    assert response.status_code == 200
    assert response.json() == {
        "id": wigilia.id,
        "name": "Wieczerza",
        "slug": "wigilia",
        "position": 0,
    }


def test_admin_changes_the_slug_and_the_position_when_sent(
    client: TestClient, sign_in_as: SignIn, admin: User, wigilia: Occasion
) -> None:
    sign_in_as(admin)

    response = client.patch(
        f"{URL}/{wigilia.id}", json={"slug": "Wieczerza Wigilijna", "position": 2}
    )

    assert response.status_code == 200
    assert response.json()["slug"] == "wieczerza-wigilijna"
    assert response.json()["position"] == 2
    assert response.json()["name"] == "Wigilia"


def test_a_renamed_occasion_shows_in_its_recipes(
    client: TestClient,
    session: Session,
    sign_in_as: SignIn,
    admin: User,
    barszcz: Recipe,
    wigilia: Occasion,
) -> None:
    barszcz.occasions = [wigilia]
    session.commit()
    sign_in_as(admin)

    client.patch(f"{URL}/{wigilia.id}", json={"name": "Wieczerza wigilijna"})

    page = client.get(f"/api/v1/recipes/{barszcz.slug}").json()
    assert [occasion["name"] for occasion in page["occasions"]] == [
        "Wieczerza wigilijna"
    ]


@pytest.mark.parametrize(
    "body",
    [{"name": "WIELKANOC"}, {"slug": "wielkanoc"}, {"slug": "wielka-noc"}],
    ids=["name-in-other-case", "same-slug", "slug-with-dashes"],
)
def test_changing_to_another_occasions_name_or_slug_is_409(
    client: TestClient,
    sign_in_as: SignIn,
    admin: User,
    wigilia: Occasion,
    wielkanoc: Occasion,
    body: dict,
) -> None:
    sign_in_as(admin)

    response = client.patch(f"{URL}/{wigilia.id}", json=body)

    assert response.status_code == 409
    assert client.get(f"{URL}/{wigilia.id}").json() == public(wigilia)


def test_renaming_an_occasion_to_its_own_name_in_other_case_works(
    client: TestClient, sign_in_as: SignIn, admin: User, wigilia: Occasion
) -> None:
    sign_in_as(admin)

    response = client.patch(f"{URL}/{wigilia.id}", json={"name": "WIGILIA"})

    assert response.status_code == 200
    assert response.json()["name"] == "WIGILIA"


@pytest.mark.parametrize(
    "body",
    [{}, {"name": None}, {"slug": None}, {"position": None}, {"slug": "!!!"}],
    ids=["empty-body", "null-name", "null-slug", "null-position", "bad-slug"],
)
def test_changing_with_invalid_data_is_422(
    client: TestClient,
    sign_in_as: SignIn,
    admin: User,
    wigilia: Occasion,
    body: dict,
) -> None:
    sign_in_as(admin)

    response = client.patch(f"{URL}/{wigilia.id}", json=body)

    assert response.status_code == 422


def test_changing_an_unknown_occasion_is_404(
    client: TestClient, sign_in_as: SignIn, admin: User, wigilia: Occasion
) -> None:
    assert wigilia.id is not None
    sign_in_as(admin)

    response = client.patch(f"{URL}/{wigilia.id + 1}", json={"name": "Sylwester"})

    assert response.status_code == 404


# --- DELETE ---


def test_admin_deletes_an_unused_occasion(
    client: TestClient, sign_in_as: SignIn, admin: User, wigilia: Occasion
) -> None:
    sign_in_as(admin)

    response = client.delete(f"{URL}/{wigilia.id}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"{URL}/{wigilia.id}").status_code == 404


def test_deleting_an_occasion_a_recipe_has_is_409(
    client: TestClient,
    session: Session,
    sign_in_as: SignIn,
    admin: User,
    barszcz: Recipe,
    wigilia: Occasion,
) -> None:
    barszcz.occasions = [wigilia]
    session.commit()
    sign_in_as(admin)

    response = client.delete(f"{URL}/{wigilia.id}")

    assert response.status_code == 409
    assert "merge" in response.json()["detail"]
    assert client.get(f"{URL}/{wigilia.id}").status_code == 200


def test_deleting_an_unknown_occasion_is_404(
    client: TestClient, sign_in_as: SignIn, admin: User, wigilia: Occasion
) -> None:
    assert wigilia.id is not None
    sign_in_as(admin)

    response = client.delete(f"{URL}/{wigilia.id + 1}")

    assert response.status_code == 404


# --- merge ---


def test_merging_moves_the_recipes_and_deletes_the_duplicate(
    client: TestClient,
    session: Session,
    sign_in_as: SignIn,
    admin: User,
    barszcz: Recipe,
    zakwas: Recipe,
    wigilia: Occasion,
    wielkanoc: Occasion,
) -> None:
    """Barszcz has both occasions and keeps one link; zakwas moves over."""
    barszcz.occasions = [wigilia, wielkanoc]
    zakwas.occasions = [wielkanoc]
    session.commit()
    links_wanted = {(barszcz.id, wigilia.id), (zakwas.id, wigilia.id)}
    sign_in_as(admin)

    response = client.post(f"{URL}/{wielkanoc.id}/merge", json={"into_id": wigilia.id})

    assert response.status_code == 200
    assert response.json() == public(wigilia)
    assert client.get(f"{URL}/{wielkanoc.id}").status_code == 404
    session.expire_all()
    links = session.exec(select(RecipeOccasion)).all()
    assert {(link.recipe_id, link.occasion_id) for link in links} == links_wanted


def test_merging_an_unused_occasion_just_deletes_it(
    client: TestClient,
    sign_in_as: SignIn,
    admin: User,
    wigilia: Occasion,
    wielkanoc: Occasion,
) -> None:
    sign_in_as(admin)

    response = client.post(f"{URL}/{wielkanoc.id}/merge", json={"into_id": wigilia.id})

    assert response.status_code == 200
    assert client.get(URL).json() == [public(wigilia)]


def test_merging_into_itself_or_an_unknown_occasion_is_422(
    client: TestClient, sign_in_as: SignIn, admin: User, wigilia: Occasion
) -> None:
    assert wigilia.id is not None
    sign_in_as(admin)

    into_itself = client.post(f"{URL}/{wigilia.id}/merge", json={"into_id": wigilia.id})
    into_nothing = client.post(
        f"{URL}/{wigilia.id}/merge", json={"into_id": wigilia.id + 1}
    )

    assert (into_itself.status_code, into_nothing.status_code) == (422, 422)
    assert client.get(f"{URL}/{wigilia.id}").status_code == 200


def test_merging_an_unknown_occasion_is_404(
    client: TestClient, sign_in_as: SignIn, admin: User, wigilia: Occasion
) -> None:
    assert wigilia.id is not None
    sign_in_as(admin)

    response = client.post(
        f"{URL}/{wigilia.id + 1}/merge", json={"into_id": wigilia.id}
    )

    assert response.status_code == 404


# --- the service after a conflict ---


@pytest.mark.usefixtures("wigilia")
def test_session_works_after_a_conflict(session: Session) -> None:
    """The service rolls back, so the same session can write again.

    Through the client this cannot fail: every request gets a fresh session.
    """
    with pytest.raises(ConflictError):
        create_occasion(session, OccasionCreate(name="WIGILIA"))

    sylwester = create_occasion(session, OccasionCreate(name="Sylwester"))

    assert sylwester.slug == "sylwester"
