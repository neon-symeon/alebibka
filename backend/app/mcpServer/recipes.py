"""Tools that mirror the recipe endpoints of the REST API (photos not yet)."""

from typing import Any

from mcp.server import MCPServer

from ..schemas import RecipeCreate, RecipeUpdate
from . import bridge
from .annotations import CREATE, DELETE, READ, UPDATE


def register(server: MCPServer) -> None:
    @server.tool(title="Lista przepisów", annotations=READ)
    async def get_recipes(
        occasion: str | None = None,
        tag: str | None = None,
        ingredient: str | None = None,
    ) -> list[dict[str, Any]]:
        """Recipes sorted by title; filters combine (GET /recipes).

        occasion is a slug (wigilia), tag a name (bezGlutenu), ingredient a whole
        product name (buraki ćwikłowe).
        """
        filters = {"occasion": occasion, "tag": tag, "ingredient": ingredient}
        params = {name: value for name, value in filters.items() if value}
        return await bridge.call_api("GET", "recipes", params=params)

    @server.tool(title="Przepis", annotations=READ)
    async def get_recipe(slug: str) -> dict[str, Any]:
        """One recipe with its ingredient list; a line is a product or a sub-recipe
        (GET /recipes/{slug})."""
        return await bridge.call_api("GET", "recipes", slug)

    @server.tool(title="Dodaj przepis", annotations=CREATE)
    async def create_recipe(data: RecipeCreate) -> dict[str, Any]:
        """Add a recipe (POST /recipes); the signed-in user becomes its author.

        A line points at a product by ingredient_id (see get_ingredients) or at a
        recipe by its slug (sub_recipe). Tags by name, occasions by slug.
        """
        return await bridge.call_api(
            "POST", "recipes", json=data.model_dump(mode="json")
        )

    @server.tool(title="Zmień przepis", annotations=UPDATE)
    async def update_recipe(slug: str, data: RecipeUpdate) -> dict[str, Any]:
        """Change a recipe; its author or an admin (PATCH /recipes/{slug}).

        Only the fields sent change. A list sent (ingredients, tags, occasions)
        replaces the whole list.
        """
        body = data.model_dump(mode="json", exclude_unset=True)
        return await bridge.call_api("PATCH", "recipes", slug, json=body)

    @server.tool(title="Usuń przepis", annotations=DELETE)
    async def delete_recipe(slug: str) -> dict[str, bool]:
        """Delete a recipe no other recipe uses; its author or an admin.

        Cannot be undone (DELETE /recipes/{slug}).
        """
        return await bridge.delete_api("recipes", slug)
