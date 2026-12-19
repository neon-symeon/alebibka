from typing import TYPE_CHECKING, Any

from sqlalchemy import ColumnElement, Index, collate, column, func
from sqlalchemy.orm import Mapped
from sqlmodel import Field, Relationship, SQLModel

from ..db import POLISH_COLLATION
from .shop_section import ShopSection
from .types import StrippedStr

if TYPE_CHECKING:
    from .links import RecipeIngredient


def squeezed(text: ColumnElement[Any] | Mapped[str] | str) -> ColumnElement[str]:
    """An ingredient name as compared: lowercase, no whitespace ("burakićwikłowe").

    One expression for the unique index below and for the ?ingredient= filter, so the
    two cannot drift apart. \\s in PostgreSQL leaves out the no-break space (U+00A0,
    common in text pasted from a PDF), so it is listed apart. lower() follows the
    Polish ICU collation, not the server's locale: under collation "C" it leaves "Ć".
    """

    without_spaces = func.regexp_replace(text, r"[\s\u00a0]", "", "g")
    return func.lower(collate(without_spaces, POLISH_COLLATION))


class IngredientBase(SQLModel):
    name: StrippedStr = Field(min_length=1, max_length=255)
    # None: not assigned yet; indexed for RESTRICT when a section is deleted
    section_id: int | None = Field(
        default=None, foreign_key="shop_sections.id", index=True, ondelete="RESTRICT"
    )


class Ingredient(IngredientBase, table=True):
    """A product added by one user; only they or an admin may change or delete it.

    Names are unique regardless of letter case and spaces, so "Buraki ćwikłowe"
    cannot sit next to "buraki ćwikłowe"; another version is a new record under
    another name ("masło Grześka").
    """

    __tablename__ = "ingredients"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("uq_ingredients_name_squeezed", squeezed(column("name")), unique=True),
    )

    id: int | None = Field(default=None, primary_key=True)

    # who added it
    user_id: int = Field(foreign_key="users.id", index=True)

    section: ShopSection | None = Relationship()

    # passive_deletes: deleting an ingredient must not null its lines first; the
    # database decides, and RESTRICT on recipe_ingredients.ingredient_id refuses it
    recipe_links: list["RecipeIngredient"] = Relationship(
        back_populates="ingredient", sa_relationship_kwargs={"passive_deletes": "all"}
    )
