# Table models (SQLModel, table=True). Alembic imports this package to see every table.
from .ingredient import Ingredient, IngredientBase
from .links import RecipeIngredient, RecipeOccasion, RecipeTag
from .occasion import Occasion, OccasionBase
from .recipe import Recipe, RecipeBase
from .shop_section import ShopSection, ShopSectionBase
from .tag import Tag, TagBase
from .user import User, UserBase

__all__ = [
    "Ingredient",
    "IngredientBase",
    "Occasion",
    "OccasionBase",
    "Recipe",
    "RecipeBase",
    "RecipeIngredient",
    "RecipeOccasion",
    "RecipeTag",
    "ShopSection",
    "ShopSectionBase",
    "Tag",
    "TagBase",
    "User",
    "UserBase",
]
