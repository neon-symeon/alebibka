"""Tools that mirror the tag endpoints of the REST API."""

from typing import Any

from mcp.server import MCPServer

from ..schemas import TagCreate, TagUpdate
from . import bridge


def register(server: MCPServer) -> None:
    @server.tool()
    async def get_tags() -> list[dict[str, Any]]:
        """Every tag sorted by name; the names feed the tag filter of get_recipes
        (GET /tags)."""
        return await bridge.call_api("GET", "tags")

    @server.tool()
    async def get_tag(tag_id: int) -> dict[str, Any]:
        """One tag (GET /tags/{tag_id})."""
        return await bridge.call_api("GET", "tags", tag_id)

    @server.tool()
    async def create_tag(data: TagCreate) -> dict[str, Any]:
        """Add a tag; the name is turned into camelCase, "bez glutenu" -> bezGlutenu
        (POST /tags). The signed-in user becomes its author. A name taken in another
        letter case is refused with the saved tag, so use that one."""
        body = data.model_dump(mode="json")
        return await bridge.call_api("POST", "tags", json=body)

    @server.tool()
    async def update_tag(tag_id: int, data: TagUpdate) -> dict[str, Any]:
        """Rename a tag; its author or an admin (PATCH /tags/{tag_id})."""
        body = data.model_dump(mode="json", exclude_unset=True)
        return await bridge.call_api("PATCH", "tags", tag_id, json=body)

    @server.tool()
    async def delete_tag(tag_id: int) -> dict[str, bool]:
        """Delete a tag no recipe has; its author or an admin. Cannot be undone
        (DELETE /tags/{tag_id})."""
        return await bridge.delete_api("tags", tag_id)
