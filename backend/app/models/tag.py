from typing import Any

from sqlalchemy import ColumnElement, Index, collate, column, func, literal
from sqlalchemy.orm import Mapped
from sqlmodel import Field, SQLModel

from ..db import POLISH_COLLATION
from .types import CamelCaseStr


def lowered(text: ColumnElement[Any] | Mapped[str] | str) -> ColumnElement[str]:
    """A tag name as compared: lowercase by the Polish ICU collation ("bezglutenu").

    One expression for the unique index below and for finding the tag that holds a
    name, so the two cannot drift apart. Under collation "C" lower() leaves "Ś".
    """

    # collate() takes only SQL expressions, so a Python string becomes a bound value
    value = literal(text) if isinstance(text, str) else text

    return func.lower(collate(value, POLISH_COLLATION))


class TagBase(SQLModel):
    name: CamelCaseStr = Field(
        min_length=1, max_length=100, schema_extra={"examples": ["bezGlutenu"]}
    )


class Tag(TagBase, table=True):
    """A tag added by one user; only they or an admin may change or delete it.

    Names are camelCase and unique regardless of letter case, so "bezglutenu"
    cannot sit next to "bezGlutenu"; everyone uses the one already saved.
    """

    __tablename__ = "tags"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("uq_tags_name_lower", lowered(column("name")), unique=True),
    )

    id: int | None = Field(default=None, primary_key=True)
    # who added it
    user_id: int = Field(foreign_key="users.id", index=True)
