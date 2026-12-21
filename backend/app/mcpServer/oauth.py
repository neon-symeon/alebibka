"""The authorization server for agents: the MCP SDK speaks OAuth, the database decides.

The SDK checks PKCE, the redirect address and the client's identity; this provider only
stores and looks things up (app/services/oauth.py). Each call runs in a thread, because
the queries block.
"""

from collections.abc import Callable
from typing import Any

import anyio.to_thread
from mcp.server.auth.provider import (
    AccessToken,
    AuthorizationCode,
    AuthorizationParams,
    AuthorizeError,
    RefreshToken,
    RegistrationError,
    TokenError,
)
from mcp.server.auth.routes import create_auth_routes, create_protected_resource_routes
from mcp.server.auth.settings import ClientRegistrationOptions, RevocationOptions
from mcp.shared.auth import OAuthClientInformationFull, OAuthToken
from pydantic import AnyHttpUrl
from sqlmodel import Session
from starlette.routing import Route

from ..services import oauth as service
from . import auth
from .auth import SCOPE

CONSENT_PATH = "/polacz-agenta"
TOKEN_SECONDS = service.OAUTH_TOKEN_DAYS * 24 * 3600


async def in_session[T](work: Callable[[Session], T]) -> T:
    """Run a blocking database job in a thread, on its own session.

    The session comes from auth.open_session (looked up at each call), because the
    tests replace it.
    """

    def job() -> T:
        with auth.open_session() as session:
            return work(session)

    return await anyio.to_thread.run_sync(job)


class AleBibkaOAuthProvider:
    """OAuthAuthorizationServerProvider backed by the oauth_* tables."""

    def __init__(self, public_url: str) -> None:
        self.public_url = public_url.rstrip("/")
        self.resource = f"{self.public_url}/mcp"

    async def get_client(self, client_id: str) -> OAuthClientInformationFull | None:
        return await in_session(lambda s: service.get_client(s, client_id))

    async def register_client(self, client_info: OAuthClientInformationFull) -> None:

        def save(session: Session) -> RegistrationError | None:
            # returned, not raised: the SDK's errors are frozen dataclasses, and the
            # session's context manager cannot let one pass through (__traceback__)
            try:
                service.register_client(session, client_info)
            except RegistrationError as error:
                return error
            return None

        error = await in_session(save)
        if error is not None:
            raise error

    async def authorize(
        self, client: OAuthClientInformationFull, params: AuthorizationParams
    ) -> str:
        """Not the end of the flow: send the browser to our consent page.

        A client that names the resource (RFC 8707) may name only /mcp: that is the
        one resource this server protects. One that names none is let through.
        """
        if params.resource and params.resource.rstrip("/") != self.resource:
            raise AuthorizeError(
                "invalid_target", f"The only resource here is {self.resource}"
            )
        client_id = client.client_id or ""
        secret = await in_session(
            lambda s: service.create_request(s, client_id, params)
        )
        return f"{self.public_url}{CONSENT_PATH}?request={secret}"

    async def load_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: str
    ) -> AuthorizationCode | None:
        client_id = client.client_id or ""
        return await in_session(
            lambda s: service.load_code(s, client_id, authorization_code)
        )

    async def exchange_authorization_code(
        self, client: OAuthClientInformationFull, authorization_code: AuthorizationCode
    ) -> OAuthToken:
        client_id = client.client_id or ""
        swapped = await in_session(
            lambda s: service.exchange_code(s, client_id, authorization_code.code)
        )
        if swapped is None:
            raise TokenError("invalid_grant", "The code is unknown or expired")
        _, secret = swapped
        # no refresh token: after 90 days the agent signs in again
        return OAuthToken(
            access_token=secret,
            token_type="Bearer",
            expires_in=TOKEN_SECONDS,
            scope=SCOPE,
        )

    async def load_refresh_token(
        self, client: OAuthClientInformationFull, refresh_token: str
    ) -> RefreshToken | None:
        return None

    async def exchange_refresh_token(
        self,
        client: OAuthClientInformationFull,
        refresh_token: RefreshToken,
        scopes: list[str],
    ) -> OAuthToken:
        raise TokenError("unsupported_grant_type", "Refresh tokens are not issued")

    async def load_access_token(self, token: str) -> AccessToken | None:
        def find(session: Session) -> AccessToken | None:
            row = service.find_oauth_token(session, token)
            if row is None or row.oauth_client_id is None:
                return None
            return AccessToken(
                token=token,
                client_id=row.oauth_client_id,
                scopes=[SCOPE],
                expires_at=int(row.expires_at.timestamp()) if row.expires_at else None,
            )

        return await in_session(find)

    async def revoke_token(self, token: AccessToken | RefreshToken) -> None:
        await in_session(
            lambda s: service.revoke_oauth_token(s, token.client_id, token.token)
        )


def oauth_routes(public_url: AnyHttpUrl) -> list[Route]:
    """/authorize, /token, /register, /revoke and the two /.well-known documents.

    They are added to the main app, not to the MCP app: the gateway hands the MCP app
    only /mcp, so routes inside it could never be reached.
    """
    provider: Any = AleBibkaOAuthProvider(str(public_url))
    resource_routes = create_protected_resource_routes(
        resource_url=AnyHttpUrl(f"{str(public_url).rstrip('/')}/mcp"),
        authorization_servers=[public_url],
        scopes_supported=[SCOPE],
        resource_name="aleBibka",
    )
    # RFC 9728 puts the document at /.well-known/oauth-protected-resource/mcp; a client
    # that misses the address in the 401 header looks at the root, so serve both
    root_route = Route(
        "/.well-known/oauth-protected-resource",
        endpoint=resource_routes[0].endpoint,
        methods=["GET", "OPTIONS"],
    )
    return [
        *create_auth_routes(
            provider,
            issuer_url=public_url,
            client_registration_options=ClientRegistrationOptions(
                enabled=True, valid_scopes=[SCOPE], default_scopes=[SCOPE]
            ),
            revocation_options=RevocationOptions(enabled=True),
        ),
        *resource_routes,
        root_route,
    ]
