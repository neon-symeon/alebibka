"""POST, PATCH and DELETE /api/v1/recipes.

Any signed-in user adds; the author or an admin changes and deletes. The body
carries the ingredient list (products by id, sub-recipes by slug), tags by name
and occasions by slug. kg, dag, dkg, l and dl are saved as g and ml.
"""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import Session, func, select

from app.models import Ingredient, Occasion, Recipe, RecipeIngredient, Tag, User
from app.models.clock import current_year
from app.schemas import RecipeCreate
from app.services import ConflictError, create_recipe, to_base_unit
from tests.helpers import saved_id

URL = "/api/v1/recipes"

SignIn = Callable[[User], None]


@pytest.fixture
def grzesiek(session: Session) -> User:
    """A signed-in user who is neither the author of the recipes nor an admin."""
    grzesiek = User(
        email="grzesiek@example.com", name="Grzesiek", google_sub="google-sub-grzesiek"
    )
    session.add(grzesiek)
    session.commit()
    session.refresh(grzesiek)

    return grzesiek


def count(session: Session, model: type) -> int:
    return session.exec(select(func.count()).select_from(model)).one()


# --- who may write ---


@pytest.mark.parametrize(
    ("method", "path"),
    [("post", ""), ("patch", "/zakwas-buraczany"), ("delete", "/zakwas-buraczany")],
    ids=["post", "patch", "delete"],
)
@pytest.mark.usefixtures("zakwas")
def test_writing_without_signing_in_is_401(
    client: TestClient, method: str, path: str
) -> None:
    response = client.request(method, URL + path, json={"title": "Kutia"})

    assert response.status_code == 401


@pytest.mark.parametrize(
    ("method", "body"),
    [("patch", {"title": "Zakwas Grześka"}), ("delete", None)],
    ids=["patch", "delete"],
)
def test_changing_someone_elses_recipe_is_403(
    client: TestClient,
    sign_in_as: SignIn,
    grzesiek: User,
    zakwas: Recipe,
    method: str,
    body: dict | None,
) -> None:
    sign_in_as(grzesiek)

    response = client.request(method, f"{URL}/{zakwas.slug}", json=body)

    assert response.status_code == 403
    assert client.get(f"{URL}/{zakwas.slug}").json()["title"] == "Zakwas buraczany"


@pytest.mark.parametrize(
    ("method", "body"),
    [("patch", {"title": "Kutia"}), ("delete", None)],
    ids=["patch", "delete"],
)
def test_unknown_recipe_is_404_before_403(
    client: TestClient, sign_in_as: SignIn, grzesiek: User, method: str, body: dict
) -> None:
    sign_in_as(grzesiek)

    response = client.request(method, f"{URL}/nie-ma-takiego", json=body)

    assert response.status_code == 404


def test_admin_changes_someone_elses_recipe_and_keeps_its_owner(
    client: TestClient, sign_in_as: SignIn, admin: User, user: User, zakwas: Recipe
) -> None:
    sign_in_as(admin)

    response = client.patch(f"{URL}/{zakwas.slug}", json={"servings": 2})

    assert response.status_code == 200
    assert response.json()["servings"] == 2
    assert response.json()["user_id"] == user.id


# --- POST ---


def test_adding_a_recipe_with_its_lines_tags_and_occasions(
    client: TestClient,
    sign_in_as: SignIn,
    session: Session,
    user: User,
    buraki: Ingredient,
    zakwas: Recipe,
    wigilia: Occasion,
) -> None:
    sign_in_as(user)

    response = client.post(
        URL,
        json={
            "title": " Barszcz z zakwasu ",
            "servings": 6,
            "ingredients": [
                {"ingredient_id": buraki.id, "quantity": 1.5, "unit": "kg"},
                {"sub_recipe": "zakwas-buraczany", "quantity": 0.4, "unit": "l"},
                {"ingredient_id": buraki.id, "note": "do dekoracji"},
            ],
            "tags": ["bez glutenu"],
            "occasions": ["wigilia"],
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Barszcz z zakwasu"
    assert body["slug"] == "barszcz-z-zakwasu"
    assert body["user_id"] == user.id
    assert body["author"] == "Szymon"
    assert body["source_year"] == current_year()
    assert [
        (line["ingredient"] and line["ingredient"]["id"], line["sub_recipe"])
        for line in body["ingredients"]
    ] == [
        (buraki.id, None),
        (None, {"slug": "zakwas-buraczany", "title": "Zakwas buraczany"}),
        (buraki.id, None),
    ]
    assert [(line["quantity"], line["unit"]) for line in body["ingredients"]] == [
        (1500, "g"),
        (400, "ml"),
        (None, None),
    ]
    assert body["ingredients"][2]["note"] == "do dekoracji"
    # the page sorts by position: saved as sent, not all 0 in insertion order
    positions = session.exec(
        select(RecipeIngredient.position).where(
            RecipeIngredient.recipe_id == body["id"]
        )
    ).all()
    assert sorted(positions) == [0, 1, 2]
    assert [tag["name"] for tag in body["tags"]] == ["bezGlutenu"]
    assert [occasion["slug"] for occasion in body["occasions"]] == ["wigilia"]
    assert response.headers["Location"] == f"{URL}/barszcz-z-zakwasu"
    assert client.get(response.headers["Location"]).json() == body


def test_an_author_sent_is_kept(
    client: TestClient, sign_in_as: SignIn, user: User
) -> None:
    sign_in_as(user)

    response = client.post(URL, json={"title": "Kutia", "author": "Babcia Zosia"})

    assert response.json()["author"] == "Babcia Zosia"


def test_a_slug_sent_replaces_the_one_from_the_title(
    client: TestClient, sign_in_as: SignIn, user: User
) -> None:
    sign_in_as(user)

    response = client.post(URL, json={"title": "Pierogi", "slug": "Pierogi Babci"})

    assert response.status_code == 201
    assert response.json()["slug"] == "pierogi-babci"


def test_a_taken_slug_is_409_and_the_next_request_works(
    client: TestClient, sign_in_as: SignIn, user: User, zakwas: Recipe
) -> None:
    sign_in_as(user)

    response = client.post(URL, json={"title": "Zakwas buraczany"})

    assert response.status_code == 409
    assert "send a slug" in response.json()["detail"]
    retry = client.post(URL, json={"title": "Zakwas buraczany", "slug": "zakwas-2"})
    assert retry.status_code == 201


@pytest.mark.parametrize(
    ("line", "detail"),
    [
        ({"ingredient_id": 999_999}, "Ingredients with id 999999 not found."),
        ({"sub_recipe": "nie-ma"}, "Recipes with slug nie-ma not found."),
    ],
    ids=["ingredient", "sub-recipe"],
)
def test_an_unknown_line_target_is_422_and_nothing_is_saved(
    client: TestClient,
    sign_in_as: SignIn,
    session: Session,
    user: User,
    line: dict,
    detail: str,
) -> None:
    sign_in_as(user)

    response = client.post(URL, json={"title": "Kutia", "ingredients": [line]})

    assert response.status_code == 422
    assert response.json()["detail"] == detail
    assert count(session, Recipe) == 0


def test_every_unknown_occasion_is_named_in_the_422(
    client: TestClient, sign_in_as: SignIn, user: User, wigilia: Occasion
) -> None:
    sign_in_as(user)

    response = client.post(
        URL, json={"title": "Kutia", "occasions": ["wigilia", "sylwester", "dozynki"]}
    )

    assert response.status_code == 422
    assert response.json()["detail"] == (
        "Occasions with slug dozynki, sylwester not found."
    )


@pytest.mark.parametrize(
    "body",
    [
        {"title": "Kutia", "user_id": 1},
        {"title": "Kutia", "image_url": "https://example.com/kutia.webp"},
        {"title": "Kutia", "ingredients": [{"quantity": 1}]},
        {"title": "Kutia", "ingredients": [{"ingredient_id": 1, "sub_recipe": "a"}]},
        {"title": "Ωμέγα"},
    ],
    ids=["user_id", "image_url", "no-target", "two-targets", "no-latin-title"],
)
def test_a_malformed_body_is_422(
    client: TestClient, sign_in_as: SignIn, user: User, body: dict
) -> None:
    sign_in_as(user)

    response = client.post(URL, json=body)

    assert response.status_code == 422


# --- tags ---


def test_a_tag_in_another_letter_case_is_the_saved_one(
    client: TestClient, sign_in_as: SignIn, session: Session, user: User
) -> None:
    session.add(Tag(name="bezGlutenu", user_id=saved_id(user)))
    session.commit()
    sign_in_as(user)

    response = client.post(URL, json={"title": "Kutia", "tags": ["BEZGLUTENU"]})

    assert [tag["name"] for tag in response.json()["tags"]] == ["bezGlutenu"]
    assert count(session, Tag) == 1


def test_a_new_tag_is_added_once_and_belongs_to_the_user(
    client: TestClient, sign_in_as: SignIn, session: Session, grzesiek: User
) -> None:
    sign_in_as(grzesiek)

    response = client.post(
        URL, json={"title": "Kutia", "tags": ["na wigilię", "naWigilię", "naWIGILIĘ"]}
    )

    tags = response.json()["tags"]
    assert [(tag["name"], tag["user_id"]) for tag in tags] == [
        ("naWigilię", grzesiek.id)
    ]
    assert count(session, Tag) == 1


# --- PATCH ---


def test_changing_the_title_keeps_the_slug_and_the_rest(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe
) -> None:
    sign_in_as(user)
    before = client.get(f"{URL}/{barszcz.slug}").json()

    response = client.patch(f"{URL}/{barszcz.slug}", json={"title": "Barszcz"})

    assert response.status_code == 200
    assert response.json() == before | {"title": "Barszcz"}


def test_a_new_slug_moves_the_recipe(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe
) -> None:
    sign_in_as(user)
    old = barszcz.slug

    response = client.patch(f"{URL}/{old}", json={"slug": "barszcz"})

    assert response.json()["slug"] == "barszcz"
    assert client.get(f"{URL}/barszcz").status_code == 200
    assert client.get(f"{URL}/{old}").status_code == 404


def test_a_list_sent_replaces_the_whole_list_and_others_stay(
    client: TestClient,
    sign_in_as: SignIn,
    session: Session,
    user: User,
    barszcz: Recipe,
    czosnek: Ingredient,
) -> None:
    sign_in_as(user)
    lines_before = count(session, RecipeIngredient)

    response = client.patch(
        f"{URL}/{barszcz.slug}",
        json={
            "ingredients": [{"ingredient_id": czosnek.id, "quantity": 2, "unit": "dag"}]
        },
    )

    body = response.json()
    assert [
        (line["ingredient"]["name"], line["quantity"], line["unit"])
        for line in body["ingredients"]
    ] == [("czosnek", 20, "g")]
    assert [tag["name"] for tag in body["tags"]] == ["bezGlutenu"]
    # barszcz had two lines, now one: the old rows are deleted, not left without a recipe
    assert count(session, RecipeIngredient) == lines_before - 1


def test_an_empty_list_empties_it(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe
) -> None:
    sign_in_as(user)

    response = client.patch(f"{URL}/{barszcz.slug}", json={"tags": []})

    assert response.json()["tags"] == []


def test_a_null_author_becomes_the_owners_name_also_for_an_admin(
    client: TestClient, sign_in_as: SignIn, admin: User, barszcz: Recipe
) -> None:
    sign_in_as(admin)

    response = client.patch(f"{URL}/{barszcz.slug}", json={"author": None})

    assert response.json()["author"] == "Szymon"


@pytest.mark.parametrize(
    "body",
    [{}, {"title": None}, {"slug": None}, {"tags": None}, {"user_id": 2}],
    ids=["empty", "null-title", "null-slug", "null-list", "user_id"],
)
def test_a_malformed_patch_is_422(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe, body: dict
) -> None:
    sign_in_as(user)

    response = client.patch(f"{URL}/{barszcz.slug}", json=body)

    assert response.status_code == 422


# --- sub-recipe loops ---


def test_a_recipe_cannot_use_itself(
    client: TestClient, sign_in_as: SignIn, user: User, zakwas: Recipe
) -> None:
    sign_in_as(user)

    response = client.patch(
        f"{URL}/{zakwas.slug}", json={"ingredients": [{"sub_recipe": zakwas.slug}]}
    )

    assert response.status_code == 422
    assert "cannot use itself" in response.json()["detail"]


def test_a_sub_recipe_that_uses_the_recipe_is_a_loop(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe, zakwas: Recipe
) -> None:
    """Barszcz uses zakwas, so zakwas cannot use barszcz."""
    sign_in_as(user)

    response = client.patch(
        f"{URL}/{zakwas.slug}", json={"ingredients": [{"sub_recipe": barszcz.slug}]}
    )

    assert response.status_code == 422
    assert "loop" in response.json()["detail"]


def test_a_loop_deeper_down_is_found(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe, zakwas: Recipe
) -> None:
    """Obiad uses barszcz, barszcz uses zakwas: zakwas cannot use obiad."""
    sign_in_as(user)
    client.post(
        URL, json={"title": "Obiad", "ingredients": [{"sub_recipe": barszcz.slug}]}
    )

    response = client.patch(
        f"{URL}/{zakwas.slug}", json={"ingredients": [{"sub_recipe": "obiad"}]}
    )

    assert response.status_code == 422
    assert [
        line["sub_recipe"]
        for line in client.get(f"{URL}/{zakwas.slug}").json()["ingredients"]
    ] == [None, None]


def test_a_loop_already_in_the_data_does_not_hang_the_check(
    client: TestClient,
    sign_in_as: SignIn,
    session: Session,
    user: User,
    barszcz: Recipe,
    zakwas: Recipe,
) -> None:
    """Zakwas uses barszcz, written past the service: the walk down must still end.

    UNION drops rows already found, so the recursion stops; UNION ALL would go round
    forever, which statement_timeout turns into an error instead of a hung test.
    """
    zakwas.ingredient_links.append(RecipeIngredient(sub_recipe=barszcz, position=2))
    session.commit()
    session.connection().execute(text("SET LOCAL statement_timeout = '2s'"))
    sign_in_as(user)
    client.post(URL, json={"title": "Obiad"})

    response = client.patch(
        f"{URL}/obiad", json={"ingredients": [{"sub_recipe": zakwas.slug}]}
    )

    assert response.status_code == 200


def test_the_same_sub_recipe_in_two_recipes_is_no_loop(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe, zakwas: Recipe
) -> None:
    """Barszcz and żurek both use zakwas: a shared sub-recipe, not a loop."""
    sign_in_as(user)

    response = client.post(
        URL,
        json={
            "title": "Żurek",
            "ingredients": [{"sub_recipe": zakwas.slug}, {"sub_recipe": barszcz.slug}],
        },
    )

    assert response.status_code == 201


# --- DELETE ---


def test_deleting_a_recipe_deletes_its_lines_but_not_its_tags(
    client: TestClient,
    sign_in_as: SignIn,
    session: Session,
    user: User,
    barszcz: Recipe,
) -> None:
    sign_in_as(user)
    lines_before = count(session, RecipeIngredient)

    response = client.delete(f"{URL}/{barszcz.slug}")

    assert response.status_code == 204
    assert client.get(f"{URL}/{barszcz.slug}").status_code == 404
    assert count(session, RecipeIngredient) == lines_before - 2
    assert count(session, Tag) == 1


def test_deleting_a_sub_recipe_in_use_is_409_for_its_author_too(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe, zakwas: Recipe
) -> None:
    sign_in_as(user)

    response = client.delete(f"{URL}/{zakwas.slug}")

    assert response.status_code == 409
    assert client.get(f"{URL}/{zakwas.slug}").status_code == 200
    assert client.delete(f"{URL}/{barszcz.slug}").status_code == 204


# --- units ---


@pytest.mark.parametrize(
    ("quantity", "unit", "expected"),
    [
        (1.5, "kg", (1500, "g")),
        # in float these give 1004.9999999999999 and 229.99999999999997
        (1.005, "kg", (1005, "g")),
        (2.3, "dl", (230, "ml")),
        (15, "dag", (150, "g")),
        (15, "dkg", (150, "g")),
        (2, "Kg", (2000, "g")),
        (0.4, "l", (400, "ml")),
        (0.4, "L", (400, "ml")),
        (2.5, "dl", (250, "ml")),
        (250, "g", (250, "g")),
        (None, "kg", (None, "g")),
        (1, "szklanka", (1, "szklanka")),
        (1, "cup", (1, "cup")),
        (3, None, (3, None)),
    ],
)
def test_metric_units_become_grams_and_millilitres(
    quantity: float | None, unit: str | None, expected: tuple
) -> None:
    assert to_base_unit(quantity, unit) == expected


# --- the service after a conflict ---


def test_session_works_after_a_conflict(
    session: Session, user: User, zakwas: Recipe
) -> None:
    """The service rolls back, so the same session writes on.

    Through the client this cannot fail: every request gets a fresh session.
    """
    with pytest.raises(ConflictError):
        create_recipe(session, RecipeCreate(title="Zakwas buraczany"), user)

    assert create_recipe(session, RecipeCreate(title="Kutia"), user).id is not None
