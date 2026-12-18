from sqlalchemy import collate
from sqlmodel import Session, col, select

from ..db import POLISH_COLLATION
from ..models import Occasion


def read_occasions(session: Session) -> list[Occasion]:
    """Every occasion sorted by name in Polish order."""

    statement = select(Occasion).order_by(collate(col(Occasion.name), POLISH_COLLATION))

    return list(session.exec(statement).all())
