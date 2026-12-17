import datetime as dt

from sqlmodel import Field, SQLModel

from .clock import utc_now
from .types import StrippedStr


class UserBase(SQLModel):
    email: StrippedStr = Field(min_length=3, max_length=255, unique=True, index=True)
    name: StrippedStr = Field(min_length=1, max_length=255)


class User(UserBase, table=True):
    __tablename__ = "users"  # pyright: ignore[reportAssignmentType]

    id: int | None = Field(default=None, primary_key=True)
    # Google ID token "sub": the stable account id, kept exactly as Google sends it
    google_sub: str = Field(min_length=1, max_length=255, unique=True)
    is_active: bool = True
    is_admin: bool = False
    created_at: dt.datetime = Field(default_factory=utc_now)  # aware, UTC
