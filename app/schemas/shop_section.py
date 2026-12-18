from pydantic import field_validator, model_validator
from sqlmodel import Field, SQLModel

from ..models import ShopSectionBase
from ..models.types import StrippedStr


class ShopSectionCreate(ShopSectionBase):
    """A new shop aisle: a name and, optionally, its place on the shopping list."""


class ShopSectionPublic(ShopSectionBase):
    """A shop aisle with its place on the shopping list."""

    id: int


class ShopSectionUpdate(SQLModel):
    """PATCH: only the fields sent change; null and an empty body are rejected."""

    name: StrippedStr | None = Field(default=None, min_length=1, max_length=50)
    position: int | None = Field(default=None, ge=0)

    @field_validator("name", "position")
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
