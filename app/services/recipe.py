from sqlalchemy import collate
from sqlmodel import Session, col, select

from ..db import POLISH_COLLATION
from ..models import Occasion, Recipe


def read_recipes(session: Session, occasion: str | None) -> list[Recipe]:
    """Recipes sorted by title in Polish order; with occasion, only those for it."""

    statement = select(Recipe)

    if occasion:
        statement = statement.where(
            col(Recipe.occasions).any(col(Occasion.slug) == occasion)
        )

    statement = statement.order_by(collate(col(Recipe.title), POLISH_COLLATION))

    return list(session.exec(statement).all())


def read_recipe(session: Session, slug: str) -> Recipe | None:

    statement = select(Recipe).where(col(Recipe.slug) == slug)

    return session.exec(statement).first()
