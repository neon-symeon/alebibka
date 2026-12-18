from sqlalchemy import collate
from sqlmodel import Session, col, select

from ..db import POLISH_COLLATION
from ..models import Ingredient


def read_ingredients(session: Session) -> list[Ingredient]:
    """Every ingredient sorted by name in Polish order."""

    statement = select(Ingredient).order_by(
        collate(col(Ingredient.name), POLISH_COLLATION)
    )

    return list(session.exec(statement).all())
