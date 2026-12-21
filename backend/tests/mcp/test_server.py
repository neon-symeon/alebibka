"""The MCP server at /mcp: who gets in, which hosts, which tools, when it is off."""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app import app
from app.config import get_settings
from app.mcpServer.gateway import McpGateway
from app.models import User
from app.schemas import RecipeCreate
from app.services.api_token import create_personal_token, revoke_token

from .helpers import result_of, rpc

TOOLS = {
    "get_recipes", "get_recipe", "create_recipe", "update_recipe", "delete_recipe",
    "get_ingredients", "get_ingredient", "create_ingredient", "update_ingredient",
    "delete_ingredient",
    "get_tags", "get_tag", "create_tag", "update_tag", "delete_tag",
    "get_occasions", "get_occasion", "create_occasion", "update_occasion",
    "delete_occasion", "merge_occasion",
    "get_shop_sections", "get_shop_section", "create_shop_section",
    "update_shop_section", "delete_shop_section",
}  # fmt: skip


def test_request_without_token_is_401(mcp: TestClient) -> None:
    assert rpc(mcp, "tools/list", {}, None).status_code == 401


def test_request_with_wrong_token_is_401(mcp: TestClient) -> None:
    assert rpc(mcp, "tools/list", {}, "abp_wrong").status_code == 401


@pytest.mark.parametrize("fault", ["revoked", "expired", "inactive user"])
def test_a_token_that_is_no_longer_good_is_401(
    mcp: TestClient, session: Session, user: User, fault: str
) -> None:
    """The verifier is wired to the token rules; the rules have their own tests."""
    days = -1 if fault == "expired" else 90
    token, secret = create_personal_token(session, user, "x", days=days)
    if fault == "revoked":
        revoke_token(session, user, token.id or 0)
    if fault == "inactive user":
        user.is_active = False
        session.commit()

    assert rpc(mcp, "tools/list", {}, secret).status_code == 401


def test_lists_the_tools(mcp: TestClient, secret: str) -> None:
    tools = result_of(rpc(mcp, "tools/list", {}, secret))["tools"]

    assert {tool["name"] for tool in tools} == TOOLS


def test_a_tool_schema_has_the_fields_of_the_api_model(
    mcp: TestClient, secret: str
) -> None:
    """The agent sees only this schema, so a change in app/schemas shows here."""
    tools = result_of(rpc(mcp, "tools/list", {}, secret))["tools"]
    create = next(tool for tool in tools if tool["name"] == "create_recipe")
    update = next(tool for tool in tools if tool["name"] == "update_recipe")

    schema = create["inputSchema"]
    assert set(schema["$defs"]["RecipeCreate"]["properties"]) == set(
        RecipeCreate.model_fields
    )
    assert schema["required"] == ["data"]
    assert "title" not in update["inputSchema"]["$defs"]["RecipeUpdate"].get(
        "required", []
    )


def test_other_host_is_refused(mcp: TestClient, secret: str) -> None:
    response = rpc(mcp, "tools/list", {}, secret, headers={"Host": "evil.example"})

    assert response.status_code == 421


def test_path_without_slash_is_served_without_redirect(
    mcp: TestClient, secret: str
) -> None:
    response = rpc(mcp, "tools/list", {}, secret, follow_redirects=False)

    assert response.status_code == 200


def test_metadata_address_follows_the_public_url(mcp: TestClient) -> None:
    response = rpc(mcp, "tools/list", {}, None)

    public_base = get_settings().public_base
    assert (
        f'resource_metadata="{public_base}/.well-known/oauth-protected-resource/mcp"'
        in response.headers["www-authenticate"]
    )


def test_a_gateway_that_has_not_started_answers_503() -> None:
    client = TestClient(McpGateway())

    assert client.post("/", json={}).status_code == 503


def test_without_public_url_the_mcp_server_is_off_and_the_api_works(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "public_url", None)

    with TestClient(app) as client:
        assert client.post("/mcp", json={}).status_code == 503
        assert client.get("/api/health").status_code == 200


def test_initialize_describes_the_server(mcp: TestClient, secret: str) -> None:
    params = {
        "protocolVersion": "2025-11-25",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"},
    }
    result = result_of(rpc(mcp, "initialize", params, secret))

    info = result["serverInfo"]
    assert info["title"] == "aleBibka"
    assert info["websiteUrl"] == "http://localhost"
    assert info["version"] == "0.1.0"
    assert info["icons"][0]["src"] == "http://localhost/favicon.svg"
    assert "get_ingredients" in result["instructions"]
