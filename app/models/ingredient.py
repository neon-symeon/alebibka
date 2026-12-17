from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship, SQLModel

from .types import OptionalText, StrippedStr

if TYPE_CHECKING:
    from .links import RecipeIngredient


class IngredientBase(SQLModel):
    name: StrippedStr = Field(min_length=1, max_length=255, unique=True)
    category: OptionalText = Field(default=None, max_length=50)  # shop aisle: "warzywa"


class Ingredient(IngredientBase, table=True):
    """Shared by all users: one "buraki" for the whole family."""

    __tablename__ = "ingredients"  # pyright: ignore[reportAssignmentType]

    id: int | None = Field(default=None, primary_key=True)
    recipe_links: list["RecipeIngredient"] = Relationship(back_populates="ingredient")
