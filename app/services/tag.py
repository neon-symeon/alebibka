from sqlalchemy import collate
from sqlmodel import Session, col, select

from ..db import POLISH_COLLATION
from ..models import Tag


def read_tags(session: Session) -> list[Tag]:
    """Every tag sorted by name in Polish order."""

    statement = select(Tag).order_by(collate(col(Tag.name), POLISH_COLLATION))

    return list(session.exec(statement).all())
