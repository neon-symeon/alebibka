"""Tools that mirror the shop section endpoints of the REST API.

Reading is open to everyone; adding, changing and deleting are for admins.
"""

from typing import Any

from mcp.server import MCPServer

from ..schemas import ShopSectionCreate, ShopSectionUpdate
from . import bridge
from .annotations import CREATE, DELETE, READ, UPDATE


def register(server: MCPServer) -> None:
    @server.tool(title="Lista działów sklepu", annotations=READ)
    async def get_shop_sections() -> list[dict[str, Any]]:
        """Shop aisles in shopping-list order, by position and then by name; group a
        shopping list by them (GET /shop-sections)."""
        return await bridge.call_api("GET", "shop-sections")

    @server.tool(title="Dział sklepu", annotations=READ)
    async def get_shop_section(section_id: int) -> dict[str, Any]:
        """One shop section (GET /shop-sections/{section_id})."""
        return await bridge.call_api("GET", "shop-sections", section_id)

    @server.tool(title="Dodaj dział sklepu", annotations=CREATE)
    async def create_shop_section(data: ShopSectionCreate) -> dict[str, Any]:
        """Add a shop section, optionally with its place on the shopping list; admins
        only (POST /shop-sections)."""
        body = data.model_dump(mode="json")
        return await bridge.call_api("POST", "shop-sections", json=body)

    @server.tool(title="Zmień dział sklepu", annotations=UPDATE)
    async def update_shop_section(
        section_id: int, data: ShopSectionUpdate
    ) -> dict[str, Any]:
        """Rename a shop section or move it on the shopping list; admins only
        (PATCH /shop-sections/{section_id}). Only the fields sent change."""
        body = data.model_dump(mode="json", exclude_unset=True)
        return await bridge.call_api("PATCH", "shop-sections", section_id, json=body)

    @server.tool(title="Usuń dział sklepu", annotations=DELETE)
    async def delete_shop_section(section_id: int) -> dict[str, bool]:
        """Delete a shop section no ingredient uses; admins only. Cannot be undone
        (DELETE /shop-sections/{section_id})."""
        return await bridge.delete_api("shop-sections", section_id)
