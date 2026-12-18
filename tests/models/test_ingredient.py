import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models import Ingredient, Recipe


def test_ingredient_names_are_unique(session: Session, buraki: Ingredient) -> None:
    session.add(Ingredient(name=buraki.name))

    with pytest.raises(IntegrityError, match="ingredients_name_key"):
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
