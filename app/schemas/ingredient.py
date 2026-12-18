from pydantic import field_validator, model_validator
from sqlmodel import Field, SQLModel

from ..models import IngredientBase
from ..models.types import StrippedStr


class IngredientCreate(IngredientBase):
    """A new product: a name and, optionally, its shop section.

    No user_id: the service takes the author from the session, never from the client.
    """


class IngredientPublic(IngredientBase):
    """A product as the front sees it: name, shop section and who added it."""

    id: int
    # the front shows "change" and "delete" only to the author (or an admin)
    user_id: int


class IngredientUpdate(SQLModel):
    """PATCH: only the fields sent change; an empty body is rejected.

    A null name is rejected; a null section_id takes the product out of its section.
    """

    name: StrippedStr | None = Field(default=None, min_length=1, max_length=255)
    section_id: int | None = None

    @field_validator("name")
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
