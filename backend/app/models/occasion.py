from sqlalchemy import Index, column, func
from sqlmodel import Field, SQLModel

from .ingredient import squeezed
from .types import SlugStr, StrippedStr


class OccasionBase(SQLModel):
    name: StrippedStr = Field(min_length=1, max_length=100)
    # page address, e.g. /okazje/wigilia; made from the name, changed only on request
    slug: SlugStr = Field(
        max_length=100, unique=True, schema_extra={"examples": ["wigilia"]}
    )
    position: int = Field(default=0, ge=0)  # order on the list, e.g. by the calendar


class Occasion(OccasionBase, table=True):
    """Holiday a recipe is made for, e.g. Wigilia; only an admin adds them.

    Two occasions cannot differ only by letter case, spaces, dashes or Polish
    letters: "Boże Narodzenie" and "bozenarodzenie" are the same occasion. The
    name is compared lowercase without whitespace, the slug (ASCII already) without
    its dashes.
    """

    __tablename__ = "occasions"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("uq_occasions_name_squeezed", squeezed(column("name")), unique=True),
        Index(
            "uq_occasions_slug_squeezed",
            func.replace(column("slug"), "-", ""),
            unique=True,
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
