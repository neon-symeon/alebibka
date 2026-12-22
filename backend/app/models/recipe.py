import datetime as dt

from sqlmodel import Field, Relationship, SQLModel

from .clock import current_year, utc_now
from .links import RecipeIngredient, RecipeOccasion, RecipeTag
from .occasion import Occasion
from .tag import Tag
from .types import OptionalText, SlugStr, StrippedStr


class RecipeBase(SQLModel):
    title: StrippedStr = Field(min_length=1, max_length=255)
    # an example, or /api/docs makes a random one from the pattern, half a screen long
    slug: SlugStr = Field(
        max_length=255,
        unique=True,
        index=True,
        schema_extra={"examples": ["barszcz-czerwony-na-zakwasie"]},
    )
    description: OptionalText = Field(default=None, max_length=2000)
    instructions: OptionalText = None  # one step per line
    time_minutes: int | None = Field(default=None, ge=1)
    servings: int | None = Field(default=None, ge=1)
    image_url: OptionalText = Field(default=None, max_length=500)
    # what the photo shows, for screen readers and Google; empty: the title stands in
    image_alt: OptionalText = Field(default=None, max_length=255)
    # where the recipe comes from
    author: OptionalText = Field(default=None, max_length=255)
    source_title: OptionalText = Field(default=None, max_length=255)
    source_year: int = Field(default_factory=current_year, ge=1800, le=2100)
    source_url: OptionalText = Field(default=None, max_length=500)
    source_page: int | None = Field(default=None, ge=1)


class Recipe(RecipeBase, table=True):
    __tablename__ = "recipes"  # pyright: ignore[reportAssignmentType]

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)  # who added it
    # plain datetime: SQLModel stores it as UTCDateTime and reads it back aware, in UTC
    created_at: dt.datetime = Field(default_factory=utc_now)
    updated_at: dt.datetime = Field(
        default_factory=utc_now, sa_column_kwargs={"onupdate": utc_now}
    )

    tags: list[Tag] = Relationship(link_model=RecipeTag)
    occasions: list[Occasion] = Relationship(link_model=RecipeOccasion)
    ingredient_links: list[RecipeIngredient] = Relationship(
        back_populates="recipe",
        cascade_delete=True,
        sa_relationship_kwargs={
            "foreign_keys": "[RecipeIngredient.recipe_id]",
            "order_by": "RecipeIngredient.position",
        },
    )
