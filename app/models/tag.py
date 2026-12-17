from sqlalchemy import Index, column, func
from sqlmodel import Field, SQLModel

from .types import CamelCaseStr


class TagBase(SQLModel):
    name: CamelCaseStr = Field(min_length=1, max_length=100)


class Tag(TagBase, table=True):
    """Shared by all users: one "bezGlutenu" tag for the whole family.

    Names are camelCase and unique regardless of letter case, so "bezglutenu"
    cannot sit next to "bezGlutenu".
    """

    __tablename__ = "tags"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("uq_tags_name_lower", func.lower(column("name")), unique=True),
    )

    id: int | None = Field(default=None, primary_key=True)
