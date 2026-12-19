"""The bridge: a tool calls the REST API of this very app, as the caller of the tool."""

from typing import Any
from urllib.parse import quote

import httpx2
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver.exceptions import ToolError
from starlette.types import ASGIApp

# the transport calls the app in this process: no network, no host check, so the
# address is only a name the HTTP client needs
IN_PROCESS_URL = "http://in-process"
API_PREFIX = "/api/v1"

_app: ASGIApp | None = None


def use_app(app: ASGIApp | None) -> None:
    """The app whose REST API the tools call; the gateway sets it at startup."""
    global _app
    _app = app


def segment(value: str | int) -> str:
    """One path segment made safe: "../tags/1" must not leave /recipes/.

    "/" and "?" are encoded. An empty text, "." and ".." are refused: the HTTP client
    resolves the dots even when they stand alone, "." would turn /recipes/. into the
    list, and an empty one gives /recipes/, which the app answers with a redirect.
    """
    text = str(value)
    if text in {"", ".", ".."}:
        raise ToolError(f"{text!r} is not a valid identifier")
    return quote(text, safe="")


async def call_api(method: str, resource: str, *keys: str | int, **kwargs: Any) -> Any:
    """Call our own REST API in-process, as the user whose token came in.

    The path is /api/v1/<resource>/<key>/..., every key encoded. The endpoint does
    the validation, the permission checks and the errors, so a tool built on it is a
    faithful copy of the API. An exception inside the app (a 500) is not caught
    here: the SDK shows the agent only "Error executing tool", never a traceback.
    """
    if _app is None:
        raise RuntimeError("the MCP server runs only inside the app's lifespan")
    access = get_access_token()
    if access is None:
        raise RuntimeError("the token verifier runs before every tool")

    path = "/".join([API_PREFIX + "/" + resource, *(segment(key) for key in keys)])
    async with httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=_app), base_url=IN_PROCESS_URL
    ) as client:
        response = await client.request(
            method, path, headers={"Authorization": f"Bearer {access.token}"}, **kwargs
        )
    # not "is_error": a 3xx is no success either, and an empty body would pass for one
    if not response.is_success:
        # ToolError reaches the agent with its text; any other exception is hidden
        # behind "Error executing tool". The text is the API's problem details.
        raise ToolError(f"{response.status_code}: {response.text}")
    # DELETE answers 204 with no body
    return response.json() if response.content else None


async def delete_api(resource: str, *keys: str | int) -> dict[str, bool]:
    """DELETE of one record; the agent gets {"deleted": true}."""
    await call_api("DELETE", resource, *keys)
    return {"deleted": True}
