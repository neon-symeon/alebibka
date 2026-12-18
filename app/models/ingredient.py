from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

from .shop_section import ShopSection
from .types import StrippedStr

if TYPE_CHECKING:
    from .links import RecipeIngredient


class IngredientBase(SQLModel):
    name: StrippedStr = Field(min_length=1, max_length=255, unique=True)
    # None: not assigned yet; indexed for RESTRICT when a section is deleted
    section_id: int | None = Field(
        default=None, foreign_key="shop_sections.id", index=True, ondelete="RESTRICT"
    )


class Ingredient(IngredientBase, table=True):
    """Shared by all users: one "buraki" for the whole family."""

    __tablename__ = "ingredients"  # pyright: ignore[reportAssignmentType]

    id: int | None = Field(default=None, primary_key=True)
    section: ShopSection | None = Relationship()
    # passive_deletes: deleting an ingredient must not null its lines first; the
    # database decides, and RESTRICT on recipe_ingredients.ingredient_id refuses it
    recipe_links: list["RecipeIngredient"] = Relationship(
        back_populates="ingredient", sa_relationship_kwargs={"passive_deletes": "all"}
    )
