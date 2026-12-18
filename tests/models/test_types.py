"""Text types from app.models.types, checked on the models that use them."""

import unicodedata

import pytest
from pydantic import ValidationError
from sqlmodel import SQLModel

from app.models import Ingredient, Occasion, Recipe, RecipeIngredient, Tag

from .helpers import INGREDIENT, LINE, OCCASION, RECIPE, TAG

# --- OptionalText ---


@pytest.mark.parametrize(
    ("model", "field", "required"),
    [
        (Recipe, "description", RECIPE),
        (Recipe, "instructions", RECIPE),
        (Recipe, "image_url", RECIPE),
        (Recipe, "image_alt", RECIPE),
        (Recipe, "author", RECIPE),
        (Recipe, "source_title", RECIPE),
        (Recipe, "source_url", RECIPE),
        (RecipeIngredient, "unit", LINE),
        (RecipeIngredient, "note", LINE),
    ],
)
@pytest.mark.parametrize("typed", [None, "", "   "], ids=["none", "empty", "spaces"])
def test_optional_text_not_given_is_none(
    model: type[SQLModel], field: str, required: dict, typed: str | None
) -> None:
    assert getattr(model.model_validate(required), field) is None  # default
    assert getattr(model.model_validate({**required, field: typed}), field) is None


def test_optional_text_is_stripped() -> None:
    line = RecipeIngredient.model_validate({**LINE, "unit": "  ml "})
    assert line.unit == "ml"


# --- SlugStr ---


@pytest.mark.parametrize(
    ("typed", "saved"),
    [
        ("Barszcz czerwony na zakwasie", "barszcz-czerwony-na-zakwasie"),
        ("Żurek z białą kiełbasą", "zurek-z-biala-kielbasa"),
        ("ŹDŹBŁO, ćma; ŚLĄSK", "zdzblo-cma-slask"),
        ("  wigilia ", "wigilia"),
        ("Pierogi -- ruskie!", "pierogi-ruskie"),
        ("wigilia-2", "wigilia-2"),
        ("Crème brûlée ß", "creme-brulee-ss"),
        ("Smørrebrød", "smorrebrod"),
        ("Œufs en gelée", "oeufs-en-gelee"),
    ],
)
@pytest.mark.parametrize(
    ("model", "required"),
    [(Recipe, RECIPE), (Occasion, OCCASION)],
    ids=["recipe", "occasion"],
)
def test_slug_becomes_lowercase_ascii_with_dashes(
    model: type[Recipe] | type[Occasion], required: dict, typed: str, saved: str
) -> None:
    assert model.model_validate({**required, "slug": typed}).slug == saved


@pytest.mark.parametrize("typed", ["", "!!!", 123, "Ψαρόσουπα"])
def test_slug_rejects_what_has_no_letters_or_digits(typed: object) -> None:
    with pytest.raises(ValidationError):
        Occasion.model_validate({**OCCASION, "slug": typed})


# --- CamelCaseStr ---


@pytest.mark.parametrize(
    ("typed", "saved"),
    [
        ("bez glutenu", "bezGlutenu"),
        ("przekąski na mecz", "przekąskiNaMecz"),
        ("uroczysta-kolacja", "uroczystaKolacja"),
        ("BezGlutenu", "bezGlutenu"),
        ("bezGlutenu", "bezGlutenu"),
        ("wigilia 2026", "wigilia2026"),
        ("żurek", "żurek"),
        ("BEZ GLUTENU", "bezGlutenu"),
        ("BEZGLUTENU", "bezglutenu"),
        ("ABC", "abc"),
        ("kuchnia PRL", "kuchniaPrl"),
        ("ŻUREK", "żurek"),
        ("bez GLUTENU", "bezGlutenu"),
        ("PRZEKĄSKI NA MECZ", "przekąskiNaMecz"),
    ],
)
def test_tag_name_becomes_camel_case(typed: str, saved: str) -> None:
    assert Tag.model_validate({**TAG, "name": typed}).name == saved


@pytest.mark.parametrize("typed", ["", "  ", "bez#glutenu", "2026wigilia", 123])
def test_tag_name_rejects_what_cannot_be_camel_case(typed: object) -> None:
    with pytest.raises(ValidationError):
        Tag.model_validate({**TAG, "name": typed})


# --- max_length after conversion ---


@pytest.mark.parametrize(
    ("model", "required", "field", "limit"),
    [
        (Tag, TAG, "name", 100),
        (Occasion, OCCASION, "slug", 100),
        (Recipe, RECIPE, "slug", 255),
    ],
)
def test_max_length_counts_the_converted_text(
    model: type[SQLModel], required: dict, field: str, limit: int
) -> None:
    # too long as typed, exactly at the limit once the spaces are gone
    typed = "  " + "a" * limit + "  "
    converted = getattr(model.model_validate({**required, field: typed}), field)
    assert converted == "a" * limit

    with pytest.raises(ValidationError):
        model.model_validate({**required, field: "a" * (limit + 1)})


# --- NFC ---
# NFD is built with unicodedata, not pasted: an editor may turn pasted text into NFC
# without a trace, and the test would compare NFC with NFC.


@pytest.mark.parametrize(
    ("model", "required", "field", "typed"),
    [
        (Ingredient, INGREDIENT, "name", "buraki ćwikłowe"),
        (RecipeIngredient, LINE, "note", "do smaku, żółć"),
        (Tag, TAG, "name", "przekąski"),
    ],
    ids=["stripped", "optional-text", "camel-case"],
)
def test_text_in_nfd_is_saved_in_nfc(
    model: type[SQLModel], required: dict, field: str, typed: str
) -> None:
    nfd = unicodedata.normalize("NFD", typed)
    assert nfd != typed  # the case really is NFD

    saved = getattr(model.model_validate({**required, field: nfd}), field)

    assert saved == unicodedata.normalize("NFC", typed)
