"""Every tool tells the client what it does to the data (tools/list)."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from .helpers import result_of, rpc


@pytest.fixture
def tools(mcp: TestClient, secret: str) -> dict[str, dict[str, Any]]:
    result = result_of(rpc(mcp, "tools/list", {}, secret))
    return {tool["name"]: tool for tool in result["tools"]}


def test_every_tool_has_a_title_and_annotations(
    tools: dict[str, dict[str, Any]],
) -> None:
    assert tools
    for name, tool in tools.items():
        assert tool.get("title"), name
        assert tool.get("annotations"), name


def test_only_get_tools_are_read_only(tools: dict[str, dict[str, Any]]) -> None:
    for name, tool in tools.items():
        read_only = tool["annotations"].get("readOnlyHint")
        assert read_only is name.startswith("get_"), name


def test_delete_and_merge_are_destructive_and_create_is_not(
    tools: dict[str, dict[str, Any]],
) -> None:
    for name, tool in tools.items():
        destructive = tool["annotations"].get("destructiveHint")
        if name.startswith(("delete_", "merge_", "update_")):
            assert destructive is True, name
        if name.startswith("create_"):
            assert destructive is False, name


def test_no_tool_reaches_outside_the_database(
    tools: dict[str, dict[str, Any]],
) -> None:
    for name, tool in tools.items():
        assert tool["annotations"].get("openWorldHint") is False, name
