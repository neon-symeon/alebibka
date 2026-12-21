"""Tools that mirror the occasion endpoints of the REST API.

Reading is open to everyone; adding, changing, deleting and merging are for admins.
"""

from typing import Any

from mcp.server import MCPServer

from ..schemas import OccasionCreate, OccasionMerge, OccasionUpdate
from . import bridge
from .annotations import CREATE, DELETE, MERGE, READ, UPDATE


def register(server: MCPServer) -> None:
    @server.tool(title="Lista okazji", annotations=READ)
    async def get_occasions() -> list[dict[str, Any]]:
        """Occasions in list order; the slug feeds the occasion filter of
        get_recipes (GET /occasions)."""
        return await bridge.call_api("GET", "occasions")

    @server.tool(title="Okazja", annotations=READ)
    async def get_occasion(occasion_id: int) -> dict[str, Any]:
        """One occasion (GET /occasions/{occasion_id})."""
        return await bridge.call_api("GET", "occasions", occasion_id)

    @server.tool(title="Dodaj okazję", annotations=CREATE)
    async def create_occasion(data: OccasionCreate) -> dict[str, Any]:
        """Add an occasion, its slug made from the name; admins only
        (POST /occasions)."""
        body = data.model_dump(mode="json")
        return await bridge.call_api("POST", "occasions", json=body)

    @server.tool(title="Zmień okazję", annotations=UPDATE)
    async def update_occasion(occasion_id: int, data: OccasionUpdate) -> dict[str, Any]:
        """Rename an occasion, move it on the list or change its slug; admins only
        (PATCH /occasions/{occasion_id}). Only the fields sent change."""
        body = data.model_dump(mode="json", exclude_unset=True)
        return await bridge.call_api("PATCH", "occasions", occasion_id, json=body)

    @server.tool(title="Usuń okazję", annotations=DELETE)
    async def delete_occasion(occasion_id: int) -> dict[str, bool]:
        """Delete an occasion no recipe has; admins only. Otherwise merge it. Cannot
        be undone (DELETE /occasions/{occasion_id})."""
        return await bridge.delete_api("occasions", occasion_id)

    @server.tool(title="Scal okazje", annotations=MERGE)
    async def merge_occasion(occasion_id: int, data: OccasionMerge) -> dict[str, Any]:
        """Merge an occasion into data.into_id: its recipes move there, then it goes;
        admins only (POST /occasions/{occasion_id}/merge). Answers the one that stays."""
        body = data.model_dump(mode="json")
        return await bridge.call_api(
            "POST", "occasions", occasion_id, "merge", json=body
        )
