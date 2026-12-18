from sqlalchemy import Index, collate, column, func
from sqlmodel import Field, SQLModel

from ..db import POLISH_COLLATION
from .types import StrippedStr


class ShopSectionBase(SQLModel):
    name: StrippedStr = Field(min_length=1, max_length=50)
    position: int = Field(default=0, ge=0)  # order on the shopping list


class ShopSection(ShopSectionBase, table=True):
    """Shop aisle for the shopping list, e.g. "warzywa".

    Names are unique regardless of letter case, like tag names.
    """

    __tablename__ = "shop_sections"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        # lower() by the ICU collation, as for tags
        Index(
            "uq_shop_sections_name_lower",
            func.lower(collate(column("name"), POLISH_COLLATION)),
            unique=True,
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
