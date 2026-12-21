import datetime as dt
from typing import Any

from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel

from .clock import utc_now


class OAuthClient(SQLModel, table=True):
    """An agent registered itself (dynamic client registration) before signing in."""

    __tablename__ = "oauth_clients"  # pyright: ignore[reportAssignmentType]

    client_id: str = Field(primary_key=True, max_length=64)
    # OAuthClientInformationFull.model_dump(mode="json"): redirect URIs, name, auth method
    info: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    created_at: dt.datetime = Field(default_factory=utc_now)


class OAuthRequest(SQLModel, table=True):
    """A pending /authorize call, waiting for the user to press "Allow" on the site."""

    __tablename__ = "oauth_requests"  # pyright: ignore[reportAssignmentType]

    id: int | None = Field(default=None, primary_key=True)
    # SHA-256 of the secret that travels in the consent page's URL, in hex
    secret_hash: str = Field(min_length=64, max_length=64, unique=True)
    client_id: str = Field(foreign_key="oauth_clients.client_id", ondelete="CASCADE")
    # AuthorizationParams.model_dump(mode="json"): PKCE challenge, redirect URI, state
    params: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    created_at: dt.datetime = Field(default_factory=utc_now)
    expires_at: dt.datetime


class OAuthCode(SQLModel, table=True):
    """A one-time code the user's consent produced; the agent swaps it for a token."""

    __tablename__ = "oauth_codes"  # pyright: ignore[reportAssignmentType]

    id: int | None = Field(default=None, primary_key=True)
    code_hash: str = Field(min_length=64, max_length=64, unique=True)
    client_id: str = Field(foreign_key="oauth_clients.client_id", ondelete="CASCADE")
    user_id: int = Field(foreign_key="users.id", ondelete="CASCADE")
    params: dict[str, Any] = Field(sa_column=Column(JSONB, nullable=False))
    created_at: dt.datetime = Field(default_factory=utc_now)
    expires_at: dt.datetime
