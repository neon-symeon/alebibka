import datetime as dt

from sqlmodel import Field, SQLModel

from .clock import utc_now
from .types import StrippedStr

PERSONAL = "personal"
OAUTH = "oauth"


class ApiTokenBase(SQLModel):
    name: StrippedStr = Field(min_length=1, max_length=100)


class ApiToken(ApiTokenBase, table=True):
    """A secret that lets an agent act as a user; only its SHA-256 hash is stored."""

    __tablename__ = "api_tokens"  # pyright: ignore[reportAssignmentType]

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="users.id", index=True)

    # SHA-256 of the secret in hex: 64 characters, looked up on every request
    token_hash: str = Field(min_length=64, max_length=64, unique=True)

    # "personal": made by hand on the site; "oauth": issued by the MCP sign-in flow
    kind: str = Field(default=PERSONAL, max_length=20)
    # the agent that signed in, for "oauth" tokens; deleting the client deletes them
    oauth_client_id: str | None = Field(
        default=None,
        foreign_key="oauth_clients.client_id",
        index=True,
        ondelete="CASCADE",
    )
    created_at: dt.datetime = Field(default_factory=utc_now)  # aware, UTC
    expires_at: dt.datetime | None = None  # None: never
    last_used_at: dt.datetime | None = None
    revoked_at: dt.datetime | None = None
