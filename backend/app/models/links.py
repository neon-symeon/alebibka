from typing import TYPE_CHECKING, Optional

from sqlalchemy import CheckConstraint
from sqlmodel import Field, Relationship, SQLModel

from .types import OptionalText

if TYPE_CHECKING:
    from .ingredient import Ingredient
    from .recipe import Recipe


class RecipeTag(SQLModel, table=True):
    __tablename__ = "recipe_tags"  # pyright: ignore[reportAssignmentType]

    recipe_id: int = Field(
        foreign_key="recipes.id", primary_key=True, ondelete="CASCADE"
    )

    # own index: the primary key starts with recipe_id, so "recipes with this tag"
    # cannot use it. RESTRICT: a tag in someone's recipe cannot vanish from it
    tag_id: int = Field(
        foreign_key="tags.id", primary_key=True, index=True, ondelete="RESTRICT"
    )


class RecipeOccasion(SQLModel, table=True):
    __tablename__ = "recipe_occasions"  # pyright: ignore[reportAssignmentType]

    recipe_id: int = Field(
        foreign_key="recipes.id", primary_key=True, ondelete="CASCADE"
    )
    # own index for the /okazje/<slug> page: "recipes for this occasion"
    occasion_id: int = Field(
        foreign_key="occasions.id", primary_key=True, index=True, ondelete="RESTRICT"
    )


class RecipeIngredient(SQLModel, table=True):
    """One line of a recipe's ingredient list: a product or another recipe.

    Exactly one of ingredient_id and sub_recipe_id is set, e.g. barszcz uses
    0.4 l of the recipe "zakwas buraczany", pierogi use 1 portion of "ciasto na pierogi"
    """

    __tablename__ = "recipe_ingredients"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint(
            "(ingredient_id IS NULL) <> (sub_recipe_id IS NULL)",
            name="ingredient_or_sub_recipe",
        ),
        CheckConstraint("sub_recipe_id <> recipe_id", name="not_own_sub_recipe"),
    )

    id: int | None = Field(default=None, primary_key=True)
    # None only before the first save: a line added through recipe.ingredient_links
    # gets its recipe_id from SQLAlchemy on commit; the column itself is NOT NULL.
    recipe_id: int | None = Field(
        default=None,
        foreign_key="recipes.id",
        index=True,
        ondelete="CASCADE",
        nullable=False,
    )
    # indexed: "recipes using this product / recipe", and PostgreSQL checks RESTRICT
    # on delete with a lookup in these columns
    ingredient_id: int | None = Field(
        default=None, foreign_key="ingredients.id", index=True, ondelete="RESTRICT"
    )
    sub_recipe_id: int | None = Field(
        default=None, foreign_key="recipes.id", index=True, ondelete="RESTRICT"
    )
    # mass in g, volume in ml; natural units as written ("łyżeczka"); None: to taste
    quantity: float | None = Field(default=None, gt=0)
    unit: OptionalText = Field(default=None, max_length=30)  # None: "3 jajka"
    note: OptionalText = Field(default=None, max_length=255)
    position: int = Field(default=0, ge=0)  # order on the ingredient list

    recipe: "Recipe" = Relationship(
        back_populates="ingredient_links",
        sa_relationship_kwargs={"foreign_keys": "[RecipeIngredient.recipe_id]"},
    )
    ingredient: Optional["Ingredient"] = Relationship(back_populates="recipe_links")
    sub_recipe: Optional["Recipe"] = Relationship(
        sa_relationship_kwargs={"foreign_keys": "[RecipeIngredient.sub_recipe_id]"},
    )
