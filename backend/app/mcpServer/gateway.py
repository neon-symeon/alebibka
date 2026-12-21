"""The MCP server at /mcp: agents use the recipes as the signed-in user.

Every request carries a personal token (Authorization: Bearer abp_...), which the
verifier checks. A tool is a mirror of one REST endpoint: it calls the endpoint
in-process with the same token, so the validation, the permissions and the errors
are the ones of the REST API.
"""

import contextlib
import logging
import tomllib
from collections.abc import AsyncGenerator
from pathlib import Path

from fastapi import FastAPI
from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import Icon
from pydantic import AnyHttpUrl
from starlette.responses import PlainTextResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from ..config import get_settings
from . import bridge, ingredients, occasions, recipes, shop_sections, tags
from .auth import SCOPE, PersonalTokenVerifier

logger = logging.getLogger(__name__)

PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"


def server_version() -> str:
    """The version from pyproject.toml; the project is not an installed package, so
    importlib.metadata does not know it. The deploy copies backend/ whole."""
    return tomllib.loads(PYPROJECT.read_text())["project"]["version"]


INSTRUCTIONS = """\
aleBibka stores Polish recipes. Each tool mirrors an endpoint of the REST API and \
works on the content of the signed-in user.

- The content is in Polish: write recipes, tags and other names in Polish.
- Before create_recipe, call get_ingredients and add the missing ingredients first.
- Ask the user before you delete or merge anything: it cannot be undone.
- The user changes only their own content; occasions and shop sections are the \
admin's.
"""


def allowed_hosts(public_url: AnyHttpUrl) -> list[str]:
    """Host headers the server accepts, against DNS rebinding: the public address
    and the local ones, each with any port."""
    names = {public_url.host or "", "localhost", "127.0.0.1"}
    return sorted(names) + [f"{name}:*" for name in sorted(names)]


def build_server(public_url: AnyHttpUrl) -> MCPServer:
    """A new server with its tools; a session manager runs only once per server."""
    site = str(public_url).rstrip("/")
    server = MCPServer(
        "aleBibka",
        title="aleBibka",
        website_url=site,
        version=server_version(),
        icons=[
            Icon(src=f"{site}/favicon.svg", mime_type="image/svg+xml", sizes=["any"])
        ],
        instructions=INSTRUCTIONS,
        token_verifier=PersonalTokenVerifier(),
        auth=AuthSettings(
            issuer_url=public_url,
            resource_server_url=AnyHttpUrl(f"{str(public_url).rstrip('/')}/mcp"),
            required_scopes=[SCOPE],
            scopes_supported=[SCOPE],
            # personal tokens carry no resource; OAuth issues tokens for /mcp only,
            # which AleBibkaOAuthProvider.authorize checks when the client names it
            validate_token_resource=False,
        ),
    )

    recipes.register(server)
    ingredients.register(server)
    tags.register(server)
    occasions.register(server)
    shop_sections.register(server)

    return server


class McpGateway:
    """The ASGI app mounted at /mcp; the server behind it is replaced at each startup.

    A session manager cannot run twice, and the test client starts the app once per
    test, so the server is built in the lifespan, not at import.
    """

    def __init__(self) -> None:
        self.inner: ASGIApp | None = None

    @contextlib.asynccontextmanager
    async def lifespan(self, app: FastAPI) -> AsyncGenerator[None]:
        public_url = get_settings().public_url
        if public_url is None:
            logger.warning("PUBLIC_URL is not set: the MCP server stays off (503)")
            yield
            return

        bridge.use_app(app)
        server = build_server(public_url)
        self.inner = server.streamable_http_app(
            streamable_http_path="/",
            stateless_http=True,
            transport_security=TransportSecuritySettings(
                allowed_hosts=allowed_hosts(public_url),
                allowed_origins=[],
            ),
        )
        try:
            async with server.session_manager.run():
                yield
        finally:
            self.inner = None
            bridge.use_app(None)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if self.inner is None:
            response = PlainTextResponse("MCP server is off", status_code=503)
            await response(scope, receive, send)
            return
        # the inner app serves one path, "/"; the route matched /mcp or /mcp/
        await self.inner(dict(scope, path="/"), receive, send)


gateway = McpGateway()
