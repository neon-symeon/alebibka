from __future__ import annotations

from sqlmodel import Field, SQLModel

from ..models import RecipeBase
from .ingredient import IngredientPublic
from .occasion import OccasionPublic
from .tag import TagPublic


class RecipePublic(RecipeBase):
    """A recipe as the front sees it in list: no owner, no timestamps."""

    id: int


class RecipePublicWithIngredients(RecipePublic):
    """One recipe on its page: ingredient lines in list order, tags, occasions."""

    # table calls them ingredient_links; the front sees "ingredients"
    ingredients: list[RecipeIngredientPublic] = Field(
        validation_alias="ingredient_links"
    )
    tags: list[TagPublic]
    occasions: list[OccasionPublic]


class RecipeIngredientPublic(SQLModel):
    """One line of the ingredient list: a product or a sub-recipe, never both."""

    ingredient: IngredientPublic | None
    sub_recipe: SubRecipePublic | None
    quantity: float | None
    unit: str | None
    note: str | None


class SubRecipePublic(SQLModel):
    """Enough of a sub-recipe to link to its page /przepisy/<slug>/."""

    slug: str
    title: str
