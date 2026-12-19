"""Who is calling: a personal token in the Authorization header becomes a user."""

import contextlib
from collections.abc import Generator

import anyio.to_thread
from mcp.server.auth.provider import AccessToken, TokenVerifier
from sqlmodel import Session

from ..db import get_engine
from ..services.api_token import find_user_by_secret

# the one scope every token has; the SDK requires a token to carry the scopes the
# server asks for
SCOPE = "recipes"


@contextlib.contextmanager
def open_session() -> Generator[Session]:
    """A database session for one token check; tests replace it."""
    with Session(get_engine()) as session:
        yield session


class PersonalTokenVerifier(TokenVerifier):
    """Accepts a personal token; client_id is the id of the user it belongs to.

    The SDK calls verify_token for every request to /mcp and answers 401 when it
    returns None. The tools do not look at the user: they pass the token on to the
    REST API (bridge.py), which decides who the user is again. So a call checks the
    token twice, here and in get_current_user, on purpose: the REST API never relies
    on this check.
    """

    async def verify_token(self, token: str) -> AccessToken | None:
        # the query is blocking: in a thread, so it does not stop the event loop
        return await anyio.to_thread.run_sync(self._verify, token)

    @staticmethod
    def _verify(token: str) -> AccessToken | None:
        with open_session() as session:
            user = find_user_by_secret(session, token)
            if user is None:
                return None
            return AccessToken(token=token, client_id=str(user.id), scopes=[SCOPE])
