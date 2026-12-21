"""Tools that mirror the ingredient (product) endpoints of the REST API."""

from typing import Any

from mcp.server import MCPServer

from ..schemas import IngredientCreate, IngredientUpdate
from . import bridge
from .annotations import CREATE, DELETE, READ, UPDATE


def register(server: MCPServer) -> None:
    @server.tool(title="Lista produktów", annotations=READ)
    async def get_ingredients() -> list[dict[str, Any]]:
        """Every product sorted by name; its id goes into a recipe line
        (GET /ingredients)."""
        return await bridge.call_api("GET", "ingredients")

    @server.tool(title="Produkt", annotations=READ)
    async def get_ingredient(ingredient_id: int) -> dict[str, Any]:
        """One product (GET /ingredients/{ingredient_id})."""
        return await bridge.call_api("GET", "ingredients", ingredient_id)

    @server.tool(title="Dodaj produkt", annotations=CREATE)
    async def create_ingredient(data: IngredientCreate) -> dict[str, Any]:
        """Add a product, optionally in a shop section (POST /ingredients).

        The signed-in user becomes its author. Look at get_ingredients first: a name
        that differs only in letter case or spacing from a saved one is refused.
        """
        body = data.model_dump(mode="json")
        return await bridge.call_api("POST", "ingredients", json=body)

    @server.tool(title="Zmień produkt", annotations=UPDATE)
    async def update_ingredient(
        ingredient_id: int, data: IngredientUpdate
    ) -> dict[str, Any]:
        """Rename a product or move it to another shop section; its author or an
        admin (PATCH /ingredients/{ingredient_id}). Only the fields sent change."""
        body = data.model_dump(mode="json", exclude_unset=True)
        return await bridge.call_api("PATCH", "ingredients", ingredient_id, json=body)

    @server.tool(title="Usuń produkt", annotations=DELETE)
    async def delete_ingredient(ingredient_id: int) -> dict[str, bool]:
        """Delete a product no recipe uses; its author or an admin. Cannot be undone
        (DELETE /ingredients/{ingredient_id})."""
        return await bridge.delete_api("ingredients", ingredient_id)
