"""The recipe photo: its description (image_alt) and, later, the file itself.

A photo without a description shows the recipe's title instead, as on
przepisy.lidl.pl; the author or an admin corrects the description with PATCH,
which keeps the slug and the photo's address.
"""

import io
import re
import time
from collections.abc import Callable
from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlmodel import Session

from app.config import get_settings
from app.models import Recipe, User
from app.services import (
    ForbiddenError,
    NoPhotoError,
    UnsupportedPhotoError,
    delete_recipe,
    delete_recipe_photo,
    save_recipe_photo,
)
from app.services.media import remove_photo_file

URL = "/api/v1/recipes"
PHOTO = "/media/recipes/1x1_barszcz-czerwony-na-zakwasie-1797638400.avif"

SignIn = Callable[[User], None]


@pytest.fixture
def barszcz_with_photo(session: Session, barszcz: Recipe) -> Recipe:
    barszcz.image_url = PHOTO
    session.add(barszcz)
    session.commit()
    session.refresh(barszcz)
    return barszcz


@pytest.fixture
def grzesiek(session: Session) -> User:
    """Signed in, but neither the author of the recipes nor an admin."""
    grzesiek = User(email="g@example.com", name="Grzesiek", google_sub="sub-g")
    session.add(grzesiek)
    session.commit()
    session.refresh(grzesiek)
    return grzesiek


# --- the description in responses ---


@pytest.mark.usefixtures("barszcz_with_photo")
def test_a_photo_without_a_description_shows_the_title(client: TestClient) -> None:
    page = client.get(f"{URL}/barszcz-czerwony-na-zakwasie").json()
    [listed] = [r for r in client.get(URL).json() if r["slug"] == page["slug"]]

    assert page["image_alt"] == "Barszcz czerwony na zakwasie"
    assert listed["image_alt"] == "Barszcz czerwony na zakwasie"


def test_a_photo_shows_its_own_description(
    client: TestClient, session: Session, barszcz_with_photo: Recipe
) -> None:
    barszcz_with_photo.image_alt = "Barszcz w białej filiżance, obok uszka"
    session.add(barszcz_with_photo)
    session.commit()

    response = client.get(f"{URL}/{barszcz_with_photo.slug}")

    assert response.json()["image_alt"] == "Barszcz w białej filiżance, obok uszka"


def test_no_photo_gives_no_description(client: TestClient, barszcz: Recipe) -> None:
    response = client.get(f"{URL}/{barszcz.slug}")

    assert response.json()["image_alt"] is None


# --- correcting the description ---


def test_patch_changes_the_description_and_keeps_the_slug_and_the_photo(
    client: TestClient,
    session: Session,
    sign_in_as: SignIn,
    admin: User,
    barszcz_with_photo: Recipe,
) -> None:
    sign_in_as(admin)

    response = client.patch(
        f"{URL}/{barszcz_with_photo.slug}",
        json={"image_alt": "  Barszcz z uszkami w głębokim talerzu "},
    )

    body = response.json()
    assert response.status_code == 200
    assert body["image_alt"] == "Barszcz z uszkami w głębokim talerzu"
    assert body["slug"] == "barszcz-czerwony-na-zakwasie"
    assert body["image_url"] == PHOTO
    session.refresh(barszcz_with_photo)
    assert barszcz_with_photo.image_alt == "Barszcz z uszkami w głębokim talerzu"


def test_a_null_description_brings_back_the_title(
    client: TestClient,
    session: Session,
    sign_in_as: SignIn,
    user: User,
    barszcz_with_photo: Recipe,
) -> None:
    barszcz_with_photo.image_alt = "stary opis"
    session.add(barszcz_with_photo)
    session.commit()
    sign_in_as(user)

    response = client.patch(
        f"{URL}/{barszcz_with_photo.slug}", json={"image_alt": None}
    )

    assert response.json()["image_alt"] == "Barszcz czerwony na zakwasie"
    session.refresh(barszcz_with_photo)
    assert barszcz_with_photo.image_alt is None  # the title is not saved as the alt


def test_a_description_over_255_characters_is_422(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe
) -> None:
    sign_in_as(user)

    response = client.patch(f"{URL}/{barszcz.slug}", json={"image_alt": "a" * 256})

    assert response.status_code == 422
    assert response.json()["errors"][0]["pointer"] == "#/image_alt"


# --- saving and deleting the photo (the service) ---


def a_photo() -> bytes:
    data = io.BytesIO()
    Image.new("RGB", (1200, 800), "orange").save(data, "JPEG")
    return data.getvalue()


def photo_file(recipe: Recipe) -> Path:
    assert recipe.image_url is not None
    return get_settings().media_dir / "recipes" / Path(recipe.image_url).name


def test_saving_a_photo_writes_the_file_and_the_address(
    session: Session, user: User, barszcz: Recipe
) -> None:
    recipe = save_recipe_photo(session, barszcz.slug, a_photo(), "Barszcz", user)

    assert recipe is not None
    assert recipe.image_url is not None
    assert re.fullmatch(
        r"/media/recipes/1x1_barszcz-czerwony-na-zakwasie-\d{10}\.avif",
        recipe.image_url,
    )
    assert recipe.image_alt == "Barszcz"
    assert Image.open(photo_file(recipe)).format == "AVIF"


def test_a_new_photo_removes_the_old_file_and_the_old_description(
    session: Session,
    user: User,
    barszcz: Recipe,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(time, "time", lambda: 1_797_638_400)
    save_recipe_photo(session, barszcz.slug, a_photo(), "stary opis", user)
    old = photo_file(barszcz)
    monkeypatch.setattr(time, "time", lambda: 1_797_638_401)

    recipe = save_recipe_photo(session, barszcz.slug, a_photo(), None, user)

    assert recipe is not None
    assert not old.exists()
    assert photo_file(recipe).exists()
    assert recipe.image_alt is None  # the title stands in


def test_two_photos_within_one_second_keep_the_file(
    session: Session,
    user: User,
    barszcz: Recipe,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The same name twice: the second file replaced the first and must stay."""
    monkeypatch.setattr(time, "time", lambda: 1_797_638_400)
    save_recipe_photo(session, barszcz.slug, a_photo(), None, user)

    recipe = save_recipe_photo(session, barszcz.slug, a_photo(), None, user)

    assert recipe is not None
    assert photo_file(recipe).exists()


def test_a_photo_for_an_unknown_recipe_is_none(session: Session, user: User) -> None:
    assert save_recipe_photo(session, "pierniczki", a_photo(), None, user) is None


def test_someone_elses_recipe_is_refused_before_the_upload_is_read(
    session: Session, barszcz: Recipe, grzesiek: User
) -> None:
    with pytest.raises(ForbiddenError):
        save_recipe_photo(session, barszcz.slug, b"not even a picture", None, grzesiek)


def test_a_bad_upload_leaves_the_old_photo(
    session: Session, user: User, barszcz: Recipe
) -> None:
    save_recipe_photo(session, barszcz.slug, a_photo(), "opis", user)
    url, old = barszcz.image_url, photo_file(barszcz)

    with pytest.raises(UnsupportedPhotoError):
        save_recipe_photo(session, barszcz.slug, b"just some text", None, user)

    session.refresh(barszcz)
    assert (barszcz.image_url, barszcz.image_alt) == (url, "opis")
    assert old.exists()


def test_a_failed_commit_removes_the_new_file_and_keeps_the_old(
    session: Session,
    user: User,
    barszcz: Recipe,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(time, "time", lambda: 1_797_638_400)
    save_recipe_photo(session, barszcz.slug, a_photo(), None, user)
    old = photo_file(barszcz)
    monkeypatch.setattr(time, "time", lambda: 1_797_638_401)
    folder = old.parent
    before = set(folder.iterdir())

    def refuse() -> None:
        raise RuntimeError("the database is gone")

    monkeypatch.setattr(session, "commit", refuse)
    with pytest.raises(RuntimeError):
        save_recipe_photo(session, barszcz.slug, a_photo(), None, user)

    assert set(folder.iterdir()) == before
    assert old.exists()


def test_deleting_the_photo_clears_the_address_and_removes_the_file(
    session: Session, user: User, barszcz: Recipe
) -> None:
    save_recipe_photo(session, barszcz.slug, a_photo(), "opis", user)
    file = photo_file(barszcz)

    recipe = delete_recipe_photo(session, barszcz.slug, user)

    assert recipe is not None
    assert (recipe.image_url, recipe.image_alt) == (None, None)
    assert not file.exists()


def test_deleting_a_photo_that_is_not_there_is_refused(
    session: Session, user: User, barszcz: Recipe
) -> None:
    with pytest.raises(NoPhotoError):
        delete_recipe_photo(session, barszcz.slug, user)


def test_deleting_the_recipe_removes_its_photo(
    session: Session, user: User, barszcz: Recipe
) -> None:
    save_recipe_photo(session, barszcz.slug, a_photo(), None, user)
    file = photo_file(barszcz)

    assert delete_recipe(session, barszcz.slug, user)
    assert not file.exists()


def test_an_address_on_another_site_or_outside_the_folder_is_left_alone() -> None:
    outside = get_settings().media_dir / "keep.txt"
    outside.write_text("not a photo")

    remove_photo_file("https://example.com/media/recipes/keep.txt")
    remove_photo_file("/media/recipes/../keep.txt")
    remove_photo_file(None)

    assert outside.exists()
    outside.unlink()


# --- PUT and DELETE /recipes/{slug}/image ---


def put_photo(
    client: TestClient,
    slug: str,
    data: bytes | None = None,
    alt: str | None = None,
    name: str = "IMG_0001.HEIC",
) -> httpx2.Response:
    files = {"file": (name, a_photo() if data is None else data, "image/jpeg")}
    form = {} if alt is None else {"alt": alt}
    return client.put(f"{URL}/{slug}/image", files=files, data=form)


def test_putting_a_photo_without_signing_in_is_401(
    client: TestClient, barszcz: Recipe
) -> None:
    assert put_photo(client, barszcz.slug).status_code == 401


def test_the_author_puts_a_photo_and_anyone_can_fetch_it(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe
) -> None:
    sign_in_as(user)

    response = put_photo(client, barszcz.slug, alt="  Barszcz w filiżance ")

    body = response.json()
    assert response.status_code == 200
    assert body["image_alt"] == "Barszcz w filiżance"
    assert body["ingredients"]  # the whole recipe, as PATCH gives
    photo = client.get(body["image_url"])
    assert photo.status_code == 200
    assert photo.headers["content-type"] == "image/avif"
    assert Image.open(io.BytesIO(photo.content)).size == (768, 768)


@pytest.mark.parametrize(
    ("typed", "saved"),
    [("  Barszcz w filiżance ", "Barszcz w filiżance"), ("   ", None)],
    ids=["stripped", "blank"],
)
def test_the_description_is_saved_stripped_and_blank_is_none(
    client: TestClient,
    session: Session,
    sign_in_as: SignIn,
    user: User,
    barszcz: Recipe,
    typed: str,
    saved: str | None,
) -> None:
    """In the database, not only in the response, which strips on its own."""
    sign_in_as(user)

    put_photo(client, barszcz.slug, alt=typed)

    session.refresh(barszcz)
    assert barszcz.image_alt == saved


def test_an_admin_puts_a_photo_on_someone_elses_recipe(
    client: TestClient, sign_in_as: SignIn, admin: User, barszcz: Recipe
) -> None:
    sign_in_as(admin)

    assert put_photo(client, barszcz.slug).status_code == 200


def test_someone_else_may_not_put_a_photo(
    client: TestClient, sign_in_as: SignIn, grzesiek: User, barszcz: Recipe
) -> None:
    sign_in_as(grzesiek)

    assert put_photo(client, barszcz.slug).status_code == 403


def test_a_photo_for_an_unknown_recipe_is_404(
    client: TestClient, sign_in_as: SignIn, user: User
) -> None:
    sign_in_as(user)

    response = put_photo(client, "pierniczki")

    assert response.status_code == 404
    assert response.json()["detail"] == "Recipe with slug pierniczki not found."


def test_a_file_that_is_not_a_picture_is_415_with_the_accepted_types(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe
) -> None:
    """The name and the Content-Type say JPEG; the content decides."""
    sign_in_as(user)

    response = put_photo(client, barszcz.slug, b"just some text", name="barszcz.jpg")

    assert response.status_code == 415
    assert response.headers["content-type"] == "application/problem+json"
    assert response.headers["accept"] == (
        "image/jpeg, image/png, image/webp, image/avif, image/heic"
    )


def test_a_photo_over_10_mb_is_413(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe
) -> None:
    sign_in_as(user)

    response = put_photo(client, barszcz.slug, b"\0" * (10 * 1024 * 1024 + 1))

    assert response.status_code == 413
    assert "retry-after" not in response.headers  # the photo will not get smaller


@pytest.mark.parametrize(
    ("files", "form", "pointer"),
    [
        ({}, {"alt": "Barszcz"}, "#/file"),
        ({"file": ("a.jpg", b"x", "image/jpeg")}, {"alt": "a" * 256}, "#/alt"),
    ],
    ids=["no-file", "long-alt"],
)
def test_a_malformed_upload_is_422(
    client: TestClient,
    sign_in_as: SignIn,
    user: User,
    barszcz: Recipe,
    files: dict,
    form: dict,
    pointer: str,
) -> None:
    sign_in_as(user)

    response = client.put(f"{URL}/{barszcz.slug}/image", files=files, data=form)

    assert response.status_code == 422
    assert [error["pointer"] for error in response.json()["errors"]] == [pointer]


def test_deleting_the_photo_is_204_and_the_file_is_gone(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe
) -> None:
    sign_in_as(user)
    url = put_photo(client, barszcz.slug).json()["image_url"]

    response = client.delete(f"{URL}/{barszcz.slug}/image")

    assert response.status_code == 204
    assert client.get(f"{URL}/{barszcz.slug}").json()["image_url"] is None
    assert client.get(url).status_code == 404


def test_deleting_a_photo_that_is_not_there_is_404(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe
) -> None:
    sign_in_as(user)

    response = client.delete(f"{URL}/{barszcz.slug}/image")

    assert response.status_code == 404
    assert (
        response.json()["detail"] == "Recipe Barszcz czerwony na zakwasie has no photo."
    )


@pytest.mark.parametrize(
    ("who", "code"), [(None, 401), ("grzesiek", 403)], ids=["anonymous", "other"]
)
def test_only_the_author_or_an_admin_deletes_the_photo(
    client: TestClient,
    request: pytest.FixtureRequest,
    sign_in_as: SignIn,
    barszcz_with_photo: Recipe,
    who: str | None,
    code: int,
) -> None:
    if who:
        sign_in_as(request.getfixturevalue(who))

    response = client.delete(f"{URL}/{barszcz_with_photo.slug}/image")

    assert response.status_code == code


def test_the_photo_address_takes_put_and_delete_only(
    client: TestClient, barszcz: Recipe
) -> None:
    response = client.get(f"{URL}/{barszcz.slug}/image")

    assert response.status_code == 405
    assert response.headers["allow"] == "DELETE, PUT"


def test_openapi_describes_the_upload_and_its_errors(client: TestClient) -> None:
    put = client.get("/api/openapi.json").json()["paths"][
        "/api/v1/recipes/{slug}/image"
    ]["put"]

    assert "multipart/form-data" in put["requestBody"]["content"]
    for code in ("401", "403", "404", "413", "415"):
        assert "application/problem+json" in put["responses"][code]["content"]
