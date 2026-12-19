"""Calling the MCP server over HTTP with JSON-RPC, as an agent's client does."""

import json
from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient

HEADERS = {
    "Accept": "application/json, text/event-stream",
    "Content-Type": "application/json",
}

# call_tool(name, **arguments): the JSON-RPC result of a tool call (see conftest.py)
Call = Callable[..., dict[str, Any]]


def rpc(
    client: TestClient,
    method: str,
    params: dict[str, Any],
    token: str | None,
    headers: dict[str, str] | None = None,
    **request: Any,
) -> Any:
    """One JSON-RPC request to /mcp; request goes on to the client's post();
    headers are added to the standard ones."""
    bearer = {"Authorization": f"Bearer {token}"} if token else {}
    all_headers = HEADERS | bearer | (headers or {})
    body: dict[str, Any] = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": params,
    }
    return client.post("/mcp", headers=all_headers, json=body, **request)


def result_of(response: Any) -> dict[str, Any]:
    """The JSON-RPC result, from a plain JSON or a one-event stream answer.

    A tool call answers with one message; with several events (progress) the last
    "data:" line would not be the result, so this reads only the final one.
    """
    assert response.status_code == 200, response.text
    text = response.text
    if response.headers["content-type"].startswith("text/event-stream"):
        data = [line[5:] for line in text.splitlines() if line.startswith("data:")]
        text = data[-1]
    return json.loads(text)["result"]


def error_text(result: dict[str, Any]) -> str:
    """The text of a failed tool call; fails the test when the call did not fail."""
    assert result["isError"] is True, result
    return result["content"][0]["text"]
