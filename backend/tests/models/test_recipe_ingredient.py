"""Lines of a recipe's ingredient list: a product or another recipe."""

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models import Ingredient, Recipe, RecipeIngredient

from .helpers import LINE


@pytest.mark.parametrize(
    ("field", "value"), [("quantity", 0), ("quantity", -1.5), ("position", -1)]
)
def test_line_numbers_outside_their_range_are_rejected(
    field: str, value: float
) -> None:
    with pytest.raises(ValidationError):
        RecipeIngredient.model_validate({**LINE, field: value})


@pytest.mark.parametrize(("field", "value"), [("quantity", 0.25), ("position", 0)])
def test_line_numbers_at_the_edge_of_their_range_are_accepted(
    field: str, value: float
) -> None:
    line = RecipeIngredient.model_validate({**LINE, field: value})
    assert getattr(line, field) == value


def test_ingredient_lines_come_in_position_order(
    session: Session, barszcz: Recipe
) -> None:
    # buraki and zakwas are at positions 0 and 1; add the next lines out of order
    barszcz.ingredient_links.append(
        RecipeIngredient(
            ingredient=Ingredient(name="pieprz", user_id=barszcz.user_id), position=3
        )
    )
    barszcz.ingredient_links.append(
        RecipeIngredient(  # to taste
            ingredient=Ingredient(name="sól", user_id=barszcz.user_id), position=2
        )
    )
    session.commit()
    session.expire(barszcz)  # forget the list in memory, read it again from the db

    # appended as 3, 2; read back sorted
    assert [line.position for line in barszcz.ingredient_links] == [0, 1, 2, 3]


def test_recipe_can_use_another_recipe_as_ingredient(
    barszcz: Recipe, zakwas: Recipe, buraki: Ingredient, czosnek: Ingredient
) -> None:
    # the barszcz's second line is the zakwas recipe, not a product
    second = barszcz.ingredient_links[1]
    assert (second.ingredient, second.sub_recipe) == (None, zakwas)
    # the zakwas keeps its own lines, both of them products
    products = [line.ingredient for line in zakwas.ingredient_links]
    assert products == [buraki, czosnek]


def test_line_cannot_be_both_product_and_sub_recipe(
    session: Session, barszcz: Recipe, zakwas: Recipe, buraki: Ingredient
) -> None:
    session.add(
        RecipeIngredient(
            recipe_id=barszcz.id, ingredient_id=buraki.id, sub_recipe_id=zakwas.id
        )
    )

    with pytest.raises(IntegrityError, match="ingredient_or_sub_recipe"):
        session.commit()


def test_line_cannot_be_neither_product_nor_sub_recipe(
    session: Session, barszcz: Recipe
) -> None:
    session.add(RecipeIngredient(recipe_id=barszcz.id))

    with pytest.raises(IntegrityError, match="ingredient_or_sub_recipe"):
        session.commit()


def test_recipe_cannot_be_its_own_sub_recipe(session: Session, zakwas: Recipe) -> None:
    session.add(
        RecipeIngredient(recipe_id=zakwas.id, sub_recipe_id=zakwas.id, position=5)
    )

    with pytest.raises(IntegrityError, match="not_own_sub_recipe"):
        session.commit()


def test_recipe_used_by_another_cannot_be_deleted(
    session: Session, barszcz: Recipe, zakwas: Recipe
) -> None:
    session.delete(zakwas)

    with pytest.raises(IntegrityError, match="recipe_ingredients_sub_recipe_id_fkey"):
        session.commit()
