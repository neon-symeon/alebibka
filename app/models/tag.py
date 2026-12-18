from sqlalchemy import Index, collate, column, func
from sqlmodel import Field, SQLModel

from ..db import POLISH_COLLATION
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
        # lower() by the ICU collation: under collation "C" it leaves "Ś" as it is
        Index(
            "uq_tags_name_lower",
            func.lower(collate(column("name"), POLISH_COLLATION)),
            unique=True,
        ),
    )

    id: int | None = Field(default=None, primary_key=True)
    # who added it: only they or an admin may change or delete it
    user_id: int = Field(foreign_key="users.id", index=True)
