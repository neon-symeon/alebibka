"""POST, PATCH and DELETE /api/v1/tags, and GET of one tag.

Anyone signed in adds a tag and becomes its author; only the author or an admin
renames or deletes it. A name taken in another letter case answers 409 with the
saved tag, so the front can offer it instead.
"""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.models import Recipe, Tag, User
from app.schemas import TagCreate
from app.services import NameTakenError, create_tag
from tests.helpers import saved_id

URL = "/api/v1/tags"

SignIn = Callable[[User], None]


@pytest.fixture
def bez_glutenu(session: Session, user: User) -> Tag:
    """A tag no recipe has yet, so its author may delete it."""
    bez_glutenu = Tag(name="bezGlutenu", user_id=saved_id(user))
    session.add(bez_glutenu)
    session.commit()
    session.refresh(bez_glutenu)

    return bez_glutenu


@pytest.fixture
def grzesiek(session: Session) -> User:
    """A signed-in user who is neither the author of the tags nor an admin."""
    grzesiek = User(
        email="grzesiek@example.com", name="Grzesiek", google_sub="google-sub-grzesiek"
    )
    session.add(grzesiek)
    session.commit()
    session.refresh(grzesiek)

    return grzesiek


def public(tag: Tag) -> dict:
    return {"id": tag.id, "name": tag.name, "user_id": tag.user_id}


# --- who may write ---


@pytest.mark.parametrize(
    ("method", "path"),
    [("post", ""), ("patch", "/1"), ("delete", "/1")],
    ids=["post", "patch", "delete"],
)
def test_writing_without_signing_in_is_401(
    client: TestClient, method: str, path: str
) -> None:
    response = client.request(method, URL + path, json={"name": "wege"})

    assert response.status_code == 401


def test_renaming_someone_elses_tag_is_403(
    client: TestClient, sign_in_as: SignIn, grzesiek: User, bez_glutenu: Tag
) -> None:
    sign_in_as(grzesiek)

    response = client.patch(f"{URL}/{bez_glutenu.id}", json={"name": "wege"})

    assert response.status_code == 403
    assert client.get(f"{URL}/{bez_glutenu.id}").json()["name"] == "bezGlutenu"


def test_deleting_someone_elses_tag_is_403(
    client: TestClient, sign_in_as: SignIn, grzesiek: User, bez_glutenu: Tag
) -> None:
    sign_in_as(grzesiek)

    response = client.delete(f"{URL}/{bez_glutenu.id}")

    assert response.status_code == 403
    assert client.get(f"{URL}/{bez_glutenu.id}").status_code == 200


# --- GET one ---


def test_one_tag_by_id(client: TestClient, user: User, bez_glutenu: Tag) -> None:
    response = client.get(f"{URL}/{bez_glutenu.id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": bez_glutenu.id,
        "name": "bezGlutenu",
        "user_id": saved_id(user),
    }


def test_unknown_tag_is_404(client: TestClient, bez_glutenu: Tag) -> None:
    assert bez_glutenu.id is not None
    response = client.get(f"{URL}/{bez_glutenu.id + 1}")

    assert response.status_code == 404


# --- POST ---


def test_user_adds_a_tag_in_camel_case_and_becomes_its_author(
    client: TestClient, sign_in_as: SignIn, user: User
) -> None:
    """A user_id sent by the client is ignored: the author is who is signed in."""
    sign_in_as(user)

    response = client.post(URL, json={"name": "bez glutenu", "user_id": 999999})

    assert response.status_code == 201
    body = response.json()
    assert body == {"id": body["id"], "name": "bezGlutenu", "user_id": saved_id(user)}
    assert response.headers["Location"] == f"{URL}/{body['id']}"
    assert client.get(response.headers["Location"]).json() == body


@pytest.mark.parametrize(
    "name", ["bezGlutenu", "bezglutenu", "BEZGLUTENU", "bez glutenu", "Bez Glutenu"]
)
def test_adding_a_taken_name_is_409_with_the_saved_tag(
    client: TestClient, sign_in_as: SignIn, user: User, bez_glutenu: Tag, name: str
) -> None:
    """Validation makes "BEZGLUTENU" "bezglutenu"; the service offers "bezGlutenu"."""
    sign_in_as(user)

    response = client.post(URL, json={"name": name})

    assert response.status_code == 409
    assert response.json() == {
        "type": "https://alebibka.pl/api/problems/taken",
        "title": "Name or address taken",
        "status": 409,
        "detail": "Tag bezGlutenu already exists.",
        "existing": public(bez_glutenu),
    }


def test_polish_capitals_count_as_the_same_name(
    client: TestClient, session: Session, sign_in_as: SignIn, user: User
) -> None:
    """lower() by the ICU collation: under collation "C" "Ś" would stay apart."""
    bez_smietany = Tag(name="bezŚmietany", user_id=saved_id(user))
    session.add(bez_smietany)
    session.commit()
    sign_in_as(user)

    response = client.post(URL, json={"name": "bezśmietany"})

    assert response.status_code == 409
    assert response.json()["existing"] == public(bez_smietany)


@pytest.mark.parametrize(
    "body",
    [{}, {"name": ""}, {"name": "   "}, {"name": "x" * 101}, {"name": "bez-glutenu!"}],
    ids=["no-name", "empty", "spaces", "too-long", "punctuation"],
)
def test_adding_invalid_data_is_422(
    client: TestClient, sign_in_as: SignIn, user: User, body: dict
) -> None:
    sign_in_as(user)

    response = client.post(URL, json=body)

    assert response.status_code == 422


# --- PATCH ---


def test_author_renames_a_tag(
    client: TestClient, sign_in_as: SignIn, user: User, bez_glutenu: Tag
) -> None:
    sign_in_as(user)

    response = client.patch(f"{URL}/{bez_glutenu.id}", json={"name": "bez pszenicy"})

    assert response.status_code == 200
    assert response.json() == {
        "id": bez_glutenu.id,
        "name": "bezPszenicy",
        "user_id": saved_id(user),
    }


def test_admin_renames_someone_elses_tag_and_the_author_stays(
    client: TestClient, sign_in_as: SignIn, admin: User, user: User, bez_glutenu: Tag
) -> None:
    sign_in_as(admin)

    response = client.patch(f"{URL}/{bez_glutenu.id}", json={"name": "bezPszenicy"})

    assert response.status_code == 200
    assert response.json()["user_id"] == saved_id(user)


def test_renaming_a_tag_to_its_own_name_in_other_case_works(
    client: TestClient, sign_in_as: SignIn, user: User, bez_glutenu: Tag
) -> None:
    sign_in_as(user)

    response = client.patch(f"{URL}/{bez_glutenu.id}", json={"name": "bezglutenu"})

    assert response.status_code == 200
    assert response.json()["name"] == "bezglutenu"


def test_renaming_to_another_tags_name_is_409_with_that_tag(
    client: TestClient,
    session: Session,
    sign_in_as: SignIn,
    user: User,
    bez_glutenu: Tag,
) -> None:
    wege = Tag(name="wege", user_id=saved_id(user))
    session.add(wege)
    session.commit()
    sign_in_as(user)

    response = client.patch(f"{URL}/{wege.id}", json={"name": "BEZGLUTENU"})

    assert response.status_code == 409
    assert response.json()["existing"] == public(bez_glutenu)
    assert client.get(f"{URL}/{wege.id}").json()["name"] == "wege"


@pytest.mark.parametrize(
    "body", [{}, {"name": None}, {"name": ""}], ids=["empty-body", "null", "empty"]
)
def test_renaming_with_invalid_data_is_422(
    client: TestClient, sign_in_as: SignIn, user: User, bez_glutenu: Tag, body: dict
) -> None:
    sign_in_as(user)

    response = client.patch(f"{URL}/{bez_glutenu.id}", json=body)

    assert response.status_code == 422


def test_renaming_an_unknown_tag_is_404(
    client: TestClient, sign_in_as: SignIn, user: User, bez_glutenu: Tag
) -> None:
    assert bez_glutenu.id is not None
    sign_in_as(user)

    response = client.patch(f"{URL}/{bez_glutenu.id + 1}", json={"name": "wege"})

    assert response.status_code == 404


# --- DELETE ---


def test_author_deletes_an_unused_tag(
    client: TestClient, sign_in_as: SignIn, user: User, bez_glutenu: Tag
) -> None:
    sign_in_as(user)

    response = client.delete(f"{URL}/{bez_glutenu.id}")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"{URL}/{bez_glutenu.id}").status_code == 404


def test_admin_deletes_someone_elses_tag(
    client: TestClient, sign_in_as: SignIn, admin: User, bez_glutenu: Tag
) -> None:
    sign_in_as(admin)

    response = client.delete(f"{URL}/{bez_glutenu.id}")

    assert response.status_code == 204


def test_deleting_a_tag_used_in_a_recipe_is_409_for_its_author_too(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe
) -> None:
    tag_id = barszcz.tags[0].id
    sign_in_as(user)

    response = client.delete(f"{URL}/{tag_id}")

    assert response.status_code == 409
    assert response.json() == {
        "type": "https://alebibka.pl/api/problems/in-use",
        "title": "Record in use",
        "status": 409,
        "detail": "Tag bezGlutenu is used in a recipe; remove it there first.",
    }
    assert client.get(f"{URL}/{tag_id}").status_code == 200


def test_deleting_an_unknown_tag_is_404(
    client: TestClient, sign_in_as: SignIn, user: User, bez_glutenu: Tag
) -> None:
    assert bez_glutenu.id is not None
    sign_in_as(user)

    response = client.delete(f"{URL}/{bez_glutenu.id + 1}")

    assert response.status_code == 404


# --- the service after a conflict ---


def test_session_works_after_a_conflict(
    session: Session, user: User, bez_glutenu: Tag
) -> None:
    """The service rolls back, so the same session finds the saved tag and writes on.

    Through the client this cannot fail: every request gets a fresh session.
    """
    with pytest.raises(NameTakenError) as conflict:
        create_tag(session, TagCreate(name="bezglutenu"), user)

    assert conflict.value.existing == bez_glutenu
    assert create_tag(session, TagCreate(name="wege"), user).id is not None
