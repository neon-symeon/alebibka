"""What the bridge guarantees, whatever the tool: the right endpoint, a safe path,
the token passed on, errors told to the agent."""

import asyncio
from typing import Any

import pytest
from fastapi.testclient import TestClient
from mcp.server.auth.provider import AccessToken
from mcp.server.mcpserver.exceptions import ToolError
from sqlmodel import Session
from starlette.responses import RedirectResponse

from app.mcpServer import bridge
from app.models import Recipe, Tag, User
from app.schemas import (
    IngredientCreate,
    OccasionCreate,
    RecipeCreate,
    ShopSectionCreate,
    TagCreate,
)
from tests.helpers import saved_id

from .helpers import Call, error_text

# (tool, arguments, method, resource, keys, extra arguments of call_api)
MAPPING = [
    ("get_recipes", {}, "GET", "recipes", (), {"params": {}}),
    (
        "get_recipes",
        {"occasion": "wigilia", "tag": "bezGlutenu", "ingredient": ""},
        "GET", "recipes", (), {"params": {"occasion": "wigilia", "tag": "bezGlutenu"}},
    ),
    ("get_recipe", {"slug": "barszcz"}, "GET", "recipes", ("barszcz",), {}),
    (
        "create_recipe", {"data": {"title": "Barszcz"}},
        "POST", "recipes", (), {"json": RecipeCreate(title="Barszcz").model_dump(mode="json")},
    ),
    (
        "update_recipe", {"slug": "barszcz", "data": {"servings": 2}},
        "PATCH", "recipes", ("barszcz",), {"json": {"servings": 2}},
    ),
    ("delete_recipe", {"slug": "barszcz"}, "DELETE", "recipes", ("barszcz",), {}),
    ("get_ingredients", {}, "GET", "ingredients", (), {}),
    ("get_ingredient", {"ingredient_id": 3}, "GET", "ingredients", (3,), {}),
    (
        "create_ingredient", {"data": {"name": "mąka"}},
        "POST", "ingredients", (), {"json": IngredientCreate(name="mąka").model_dump(mode="json")},
    ),
    (
        "update_ingredient", {"ingredient_id": 3, "data": {"name": "mąka żytnia"}},
        "PATCH", "ingredients", (3,), {"json": {"name": "mąka żytnia"}},
    ),
    ("delete_ingredient", {"ingredient_id": 3}, "DELETE", "ingredients", (3,), {}),
    ("get_tags", {}, "GET", "tags", (), {}),
    ("get_tag", {"tag_id": 4}, "GET", "tags", (4,), {}),
    (
        "create_tag", {"data": {"name": "wegańskie"}},
        "POST", "tags", (), {"json": TagCreate(name="wegańskie").model_dump(mode="json")},
    ),
    (
        "update_tag", {"tag_id": 4, "data": {"name": "bezJajek"}},
        "PATCH", "tags", (4,), {"json": {"name": "bezJajek"}},
    ),
    ("delete_tag", {"tag_id": 4}, "DELETE", "tags", (4,), {}),
    ("get_occasions", {}, "GET", "occasions", (), {}),
    ("get_occasion", {"occasion_id": 5}, "GET", "occasions", (5,), {}),
    (
        "create_occasion", {"data": {"name": "Wigilia"}},
        "POST", "occasions", (), {"json": OccasionCreate(name="Wigilia").model_dump(mode="json")},
    ),
    (
        "update_occasion", {"occasion_id": 5, "data": {"position": 1}},
        "PATCH", "occasions", (5,), {"json": {"position": 1}},
    ),
    ("delete_occasion", {"occasion_id": 5}, "DELETE", "occasions", (5,), {}),
    (
        "merge_occasion", {"occasion_id": 5, "data": {"into_id": 6}},
        "POST", "occasions", (5, "merge"), {"json": {"into_id": 6}},
    ),
    ("get_shop_sections", {}, "GET", "shop-sections", (), {}),
    ("get_shop_section", {"section_id": 7}, "GET", "shop-sections", (7,), {}),
    (
        "create_shop_section", {"data": {"name": "pieczywo"}},
        "POST", "shop-sections", (), {"json": ShopSectionCreate(name="pieczywo").model_dump(mode="json")},
    ),
    (
        "update_shop_section", {"section_id": 7, "data": {"position": 2}},
        "PATCH", "shop-sections", (7,), {"json": {"position": 2}},
    ),
    ("delete_shop_section", {"section_id": 7}, "DELETE", "shop-sections", (7,), {}),
]  # fmt: skip


@pytest.mark.parametrize(
    ("tool", "arguments", "method", "resource", "keys", "extra"),
    MAPPING,
    ids=[f"{row[0]}-{i}" for i, row in enumerate(MAPPING)],
)
def test_every_tool_calls_its_endpoint(
    call: Call,
    monkeypatch: pytest.MonkeyPatch,
    tool: str,
    arguments: dict[str, Any],
    method: str,
    resource: str,
    keys: tuple[str | int, ...],
    extra: dict[str, Any],
) -> None:
    """Method, path and body of each tool, without a database: a typo in a path, a
    lost filter or a body with fields the agent did not send shows here."""
    seen: list[tuple[Any, ...]] = []

    async def record(method: str, resource: str, *keys: Any, **extra: Any) -> Any:
        seen.append((method, resource, keys, extra))
        return [] if method == "GET" and not keys else {}

    monkeypatch.setattr(bridge, "call_api", record)

    call(tool, **arguments)

    assert seen == [(method, resource, keys, extra)]


def test_a_slug_cannot_leave_its_endpoint(
    call: Call, session: Session, user: User, zakwas: Recipe
) -> None:
    """get_recipe("../tags/1") must not read, change or delete a tag."""
    tag = Tag(name="bezGlutenu", user_id=saved_id(user))
    session.add(tag)
    session.commit()
    path = f"../tags/{tag.id}"

    assert "404" in error_text(call("get_recipe", slug=path))
    assert "404" in error_text(call("delete_recipe", slug=path))
    assert "404" in error_text(call("update_recipe", slug=path, data={"servings": 2}))
    assert call("get_tag", tag_id=tag.id)["structuredContent"]["name"] == "bezGlutenu"


@pytest.mark.parametrize("slug", [".", ".."])
def test_a_slug_of_dots_is_refused(call: Call, zakwas: Recipe, slug: str) -> None:
    """The HTTP client would resolve it: "." to the list, ".." to the API's root."""
    text = error_text(call("get_recipe", slug=slug))

    assert "not a valid identifier" in text


def test_a_question_mark_in_a_slug_is_part_of_the_slug(
    call: Call, zakwas: Recipe
) -> None:
    text = error_text(call("get_recipe", slug="zakwas-buraczany?x=1"))

    assert "404" in text


def test_the_agent_sees_the_problem_details_of_the_api(call: Call) -> None:
    text = error_text(call("get_recipe", slug="nie-ma"))

    assert "404:" in text
    assert "Recipe with slug nie-ma not found" in text


def test_a_crash_inside_the_api_shows_the_agent_no_details(
    mcp: TestClient, call: Call, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("secret-detail")

    monkeypatch.setattr("app.api.recipes.read_recipes", boom)

    text = error_text(call("get_recipes"))

    assert "secret-detail" not in text


@pytest.mark.parametrize(
    ("value", "encoded"),
    [
        ("a/b", "a%2Fb"),
        ("a?x=1", "a%3Fx%3D1"),
        ("zakwas-buraczany", "zakwas-buraczany"),
        (3, "3"),
    ],
)
def test_segment_encodes_what_would_leave_the_path(
    value: str | int, encoded: str
) -> None:
    assert bridge.segment(value) == encoded


@pytest.mark.parametrize("value", ["", ".", ".."])
def test_segment_refuses_what_the_client_would_resolve(value: str) -> None:
    with pytest.raises(ToolError):
        bridge.segment(value)


def test_a_redirect_from_the_api_is_an_error_not_a_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A 3xx has no body, so it must not look like the 204 of a delete."""

    async def redirecting(scope: Any, receive: Any, send: Any) -> None:
        await RedirectResponse("/elsewhere")(scope, receive, send)

    token = AccessToken(token="t", client_id="1", scopes=[])
    monkeypatch.setattr(bridge, "get_access_token", lambda: token)
    bridge.use_app(redirecting)
    try:
        with pytest.raises(ToolError, match="307"):
            asyncio.run(bridge.delete_api("recipes", "x"))
    finally:
        bridge.use_app(None)
