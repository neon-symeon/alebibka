from sqlmodel import Field, SQLModel

from .types import SlugStr, StrippedStr


class OccasionBase(SQLModel):
    name: StrippedStr = Field(min_length=1, max_length=100, unique=True)
    slug: SlugStr = Field(
        max_length=100, unique=True
    )  # page address, e.g. /okazje/wigilia


class Occasion(OccasionBase, table=True):
    """Holiday a recipe is made for, e.g. Wigilia."""

    __tablename__ = "occasions"  # pyright: ignore[reportAssignmentType]

    id: int | None = Field(default=None, primary_key=True)
