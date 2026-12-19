import pytest
from psycopg.errors import NotNullViolation
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models import Ingredient, Recipe, User
from tests.helpers import saved_id


@pytest.mark.parametrize(
    "second",
    [
        "buraki ćwikłowe",
        "Buraki Ćwikłowe",
        "burakićwikłowe",
        "buraki\u00a0ćwikłowe",
    ],
    ids=["same", "polish-case", "no-space", "no-break-space"],
)
def test_ingredient_names_are_unique_regardless_of_case_and_spaces(
    session: Session, user: User, buraki: Ingredient, second: str
) -> None:
    """A name the ?ingredient= filter treats as buraki cannot be a second product.

    The unique index and the filter use one expression, squeezed().
    """
    session.add(Ingredient(name=second, user_id=saved_id(user)))

    with pytest.raises(IntegrityError, match="uq_ingredients_name_squeezed"):
        session.commit()


def test_two_recipes_share_one_product(
    barszcz: Recipe, zakwas: Recipe, buraki: Ingredient
) -> None:
    assert barszcz.ingredient_links[0].ingredient is buraki
    assert zakwas.ingredient_links[0].ingredient is buraki


def test_ingredient_used_by_a_recipe_cannot_be_deleted(
    session: Session, barszcz: Recipe, buraki: Ingredient
) -> None:
    session.delete(buraki)

    with pytest.raises(IntegrityError, match="recipe_ingredients_ingredient_id_fkey"):
        session.commit()


def test_ingredient_needs_an_author(session: Session) -> None:
    # user_id left out on purpose: the database must reject the row
    session.add(Ingredient(name="kmin rzymski"))  # pyright: ignore[reportCallIssue]

    with pytest.raises(IntegrityError) as error:
        session.commit()

    assert isinstance(error.value.orig, NotNullViolation)
    assert error.value.orig.diag.column_name == "user_id"
