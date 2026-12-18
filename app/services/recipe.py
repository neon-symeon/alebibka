from sqlalchemy import collate
from sqlmodel import Session, col, select

from ..db import POLISH_COLLATION
from ..models import Ingredient, Occasion, Recipe, RecipeIngredient, Tag
from ..models.ingredient import squeezed


def read_recipes(
    session: Session,
    occasion: str | None = None,
    tag: str | None = None,
    ingredient: str | None = None,
) -> list[Recipe]:
    """Recipes sorted by title in Polish order; each filter given narrows the list.

    The tag name must match exactly, as tags are stored in camelCase; the ingredient
    name ignores letter case and whitespace but must be whole: "buraki" does not find
    "buraki ćwikłowe", as the front picks names from GET /ingredients. Only the
    recipe's own lines count, not its sub-recipes.
    """

    statement = select(Recipe)

    if occasion:
        statement = statement.where(
            col(Recipe.occasions).any(col(Occasion.slug) == occasion)
        )

    if tag:
        statement = statement.where(col(Recipe.tags).any(col(Tag.name) == tag))

    if ingredient:
        statement = statement.where(
            col(Recipe.ingredient_links).any(
                col(RecipeIngredient.ingredient).has(
                    squeezed(col(Ingredient.name)) == squeezed(ingredient)
                )
            )
        )

    statement = statement.order_by(collate(col(Recipe.title), POLISH_COLLATION))

    return list(session.exec(statement).all())


def read_recipe(session: Session, slug: str) -> Recipe | None:
    """The recipe with this slug, or None."""

    statement = select(Recipe).where(col(Recipe.slug) == slug)

    return session.exec(statement).first()
