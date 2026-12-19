from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..models import OccasionBase
from ..models.types import SlugStr, StrippedStr, slugify


class OccasionCreate(BaseModel):
    """A new occasion: a name and, optionally, its place on the list.

    No slug: the service makes it from the name ("Boże Narodzenie" ->
    "boze-narodzenie"), so the name decides whether the occasion already exists.
    """

    model_config = ConfigDict(extra="forbid")

    name: StrippedStr = Field(min_length=1, max_length=100)
    position: int = Field(default=0, ge=0)

    @field_validator("name")
    @classmethod
    def name_gives_a_slug(cls, value: str) -> str:
        """The slug comes from the name, so the name must give a usable one."""
        slug = slugify(value)
        if not slug:
            raise ValueError("needs Latin letters or digits for the page address")
        if len(slug) > 100:
            raise ValueError("gives a page address longer than 100 characters")
        return value


class OccasionPublic(OccasionBase):
    """An occasion with its page address (/okazje/<slug>) and place on the list."""

    id: int


class OccasionUpdate(BaseModel):
    """PATCH: only the fields sent change; null and an empty body are rejected.

    Recipes point at the occasion by id, so a change shows in all of them at once.
    The slug changes only when sent (a new name keeps the old one); old
    /okazje/<slug> links then stop working. Plain pydantic models: SQLModel's
    config type rejects ConfigDict in pyright.
    """

    model_config = ConfigDict(extra="forbid")

    name: StrippedStr | None = Field(default=None, min_length=1, max_length=100)
    slug: SlugStr | None = Field(default=None, max_length=100)
    position: int | None = Field(default=None, ge=0)

    @field_validator("name", "slug", "position")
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


class OccasionMerge(BaseModel):
    """Merge this occasion into another: its recipes move there, then it goes.

    For two occasions that turned out to be one ("Boże Narodzenie" and "Święta").
    """

    model_config = ConfigDict(extra="forbid")

    into_id: int = Field(ge=1, description="The occasion that stays")
