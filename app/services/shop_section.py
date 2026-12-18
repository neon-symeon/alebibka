from sqlalchemy import collate
from sqlmodel import Session, col, select

from ..db import POLISH_COLLATION
from ..models import ShopSection


def read_shop_sections(session: Session) -> list[ShopSection]:
    """Shop sections in shopping-list order: by position, then by name in Polish order.

    The data migration gives every section position 0, so the name decides at first.
    """

    statement = select(ShopSection).order_by(
        col(ShopSection.position), collate(col(ShopSection.name), POLISH_COLLATION)
    )

    return list(session.exec(statement).all())
