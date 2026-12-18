from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, field_validator, model_validator
from sqlmodel import Field, SQLModel

from ..models import RecipeBase
from ..models.types import CamelCaseStr, OptionalText, SlugStr, StrippedStr, slugify
from .ingredient import IngredientPublic
from .occasion import OccasionPublic
from .tag import TagPublic


class RecipePublic(RecipeBase):
    """A recipe as the front sees it in list: no timestamps."""

    id: int
    # the front shows "change" and "delete" only to the author (or an admin)
    user_id: int

    @model_validator(mode="after")
    def title_as_image_alt(self):
        """A photo without its own description gets the title, as on przepisy.lidl.pl.

        Without a photo there is nothing to describe, so the field stays empty.
        """
        if self.image_url is not None and self.image_alt is None:
            self.image_alt = self.title
        return self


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


# --- writing ---

TagName = Annotated[CamelCaseStr, Field(min_length=1, max_length=100)]
# what has its own page is pointed at by slug: sub-recipes, occasions (api.md)
OccasionSlug = Annotated[SlugStr, Field(max_length=100)]


class RecipeLineIn(BaseModel):
    """One line of the ingredient list sent by the client: a product or a sub-recipe.

    The product by id (from GET /ingredients), the sub-recipe by slug, as on its
    page. The unit as written; the service turns kg, dag and l into g and ml.
    """

    model_config = ConfigDict(extra="forbid")

    ingredient_id: int | None = Field(default=None, ge=1)
    sub_recipe: SlugStr | None = Field(default=None, max_length=255)
    quantity: float | None = Field(default=None, gt=0)
    unit: OptionalText = Field(default=None, max_length=30)
    note: OptionalText = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def one_target(self):
        if (self.ingredient_id is None) == (self.sub_recipe is None):
            raise ValueError("give exactly one of ingredient_id and sub_recipe")
        return self


class RecipeCreate(BaseModel):
    """A new recipe with its ingredient list, tags and occasions.

    The slug comes from the title unless sent, e.g. for a second "Pierogi". No
    user_id: the service takes the author from the session. Tags by name: the
    service finds a saved one in any letter case or adds it. Occasions by slug,
    as in ?occasion=. An empty author becomes the signed-in user's name.
    """

    model_config = ConfigDict(extra="forbid")

    title: StrippedStr = Field(min_length=1, max_length=255)
    slug: SlugStr | None = Field(default=None, max_length=255)
    description: OptionalText = Field(default=None, max_length=2000)
    instructions: OptionalText = None
    time_minutes: int | None = Field(default=None, ge=1)
    servings: int | None = Field(default=None, ge=1)
    author: OptionalText = Field(default=None, max_length=255)
    source_title: OptionalText = Field(default=None, max_length=255)
    source_year: int | None = Field(default=None, ge=1800, le=2100)
    source_url: OptionalText = Field(default=None, max_length=500)
    source_page: int | None = Field(default=None, ge=1)

    ingredients: list[RecipeLineIn] = []
    tags: list[TagName] = []
    occasions: list[OccasionSlug] = []

    @model_validator(mode="after")
    def slug_from_title(self):
        """Without a slug the title must give one: Latin letters or digits."""
        if self.slug is None:
            slug = slugify(self.title)
            if not slug:
                raise ValueError(
                    "title needs Latin letters or digits for the page address; "
                    "send a slug"
                )
            if len(slug) > 255:
                raise ValueError("title gives a page address over 255 characters")
            self.slug = slug
        return self


class RecipeUpdate(BaseModel):
    """PATCH: only the fields sent change; an empty body is rejected.

    A list sent replaces the whole list (ingredients, tags, occasions); [] empties
    it. Null is rejected for the title, the slug, the source year and the lists;
    for any other field it clears it. The slug changes only when sent; old
    /przepisy/<slug>/ links then stop working.
    """

    model_config = ConfigDict(extra="forbid")

    title: StrippedStr | None = Field(default=None, min_length=1, max_length=255)
    slug: SlugStr | None = Field(default=None, max_length=255)
    description: OptionalText = Field(default=None, max_length=2000)
    instructions: OptionalText = None
    time_minutes: int | None = Field(default=None, ge=1)
    servings: int | None = Field(default=None, ge=1)
    author: OptionalText = Field(default=None, max_length=255)
    source_title: OptionalText = Field(default=None, max_length=255)
    source_year: int | None = Field(default=None, ge=1800, le=2100)
    source_url: OptionalText = Field(default=None, max_length=500)
    source_page: int | None = Field(default=None, ge=1)
    # the photo itself comes through PUT /recipes/{slug}/image; its description may
    # be corrected here without a new photo, keeping the slug and the file name
    image_alt: OptionalText = Field(default=None, max_length=255)

    ingredients: list[RecipeLineIn] | None = None
    tags: list[TagName] | None = None
    occasions: list[OccasionSlug] | None = None

    @field_validator("title", "slug", "source_year", "ingredients", "tags", "occasions")
    @classmethod
    def reject_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("must not be null; omit the field instead")
        return value

    @model_validator(mode="after")
    def require_any_field(self):
        if not self.model_fields_set:
            raise ValueError("at least one field is required")
        return self
