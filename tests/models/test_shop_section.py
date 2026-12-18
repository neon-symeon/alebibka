import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models import Ingredient, ShopSection, User
from tests.helpers import saved_id

from .helpers import SHOP_SECTION


def test_shop_section_name_is_stripped() -> None:
    section = ShopSection.model_validate({**SHOP_SECTION, "name": "  warzywa "})
    assert section.name == "warzywa"


@pytest.mark.parametrize("typed", ["", "   "], ids=["empty", "spaces"])
def test_shop_section_rejects_empty_name(typed: str) -> None:
    with pytest.raises(ValidationError):
        ShopSection.model_validate({**SHOP_SECTION, "name": typed})


def test_shop_section_position_defaults_to_zero() -> None:
    assert ShopSection.model_validate(SHOP_SECTION).position == 0


@pytest.mark.parametrize(("field", "value"), [("position", -1)])
def test_shop_section_numbers_outside_their_range_are_rejected(
    field: str, value: int
) -> None:
    with pytest.raises(ValidationError):
        ShopSection.model_validate({**SHOP_SECTION, field: value})


@pytest.mark.parametrize(("field", "value"), [("position", 0)])
def test_shop_section_numbers_at_the_edge_of_their_range_are_accepted(
    field: str, value: int
) -> None:
    section = ShopSection.model_validate({**SHOP_SECTION, field: value})
    assert getattr(section, field) == value


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("warzywa", "warzywa"),
        ("warzywa", "Warzywa"),
        ("żywność gotowa", "Żywność gotowa"),
    ],
    ids=["same", "ascii-case", "polish-case"],
)
def test_shop_section_names_are_unique_regardless_of_case(
    session: Session, first: str, second: str
) -> None:
    session.add(ShopSection(name=first))
    session.commit()
    session.add(ShopSection(name=second))

    with pytest.raises(IntegrityError, match="uq_shop_sections_name_lower"):
        session.commit()


def test_ingredient_without_a_section_is_saved(session: Session, user: User) -> None:
    kmin = Ingredient(name="kmin rzymski", user_id=saved_id(user))
    session.add(kmin)
    session.commit()

    assert kmin.section is None


def test_section_shared_by_two_ingredients(
    warzywa: ShopSection, buraki: Ingredient, czosnek: Ingredient
) -> None:
    assert buraki.section is warzywa
    assert czosnek.section is warzywa


def test_section_used_by_an_ingredient_cannot_be_deleted(
    session: Session, warzywa: ShopSection, buraki: Ingredient
) -> None:
    session.delete(warzywa)

    with pytest.raises(IntegrityError, match="ingredients_section_id_fkey"):
        session.commit()
