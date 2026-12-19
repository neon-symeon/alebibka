"""Tag tools: what the bridge adds, not the REST rules again."""

from collections.abc import Callable
from typing import Any

from .helpers import Call, error_text


def test_get_tags_equals_the_rest_endpoint(
    call: Call, rest_get: Callable[[str], Any]
) -> None:
    call("create_tag", data={"name": "bez glutenu"})

    assert call("get_tags")["structuredContent"]["result"] == rest_get("/tags")


def test_the_saved_tag_reaches_the_agent_when_the_name_is_taken(call: Call) -> None:
    call("create_tag", data={"name": "bez glutenu"})

    text = error_text(call("create_tag", data={"name": "BEZGLUTENU"}))

    assert "409" in text
    assert "bezGlutenu" in text  # the existing tag, so the agent can use it


def test_someone_elses_tag_is_not_theirs_to_change(
    call: Call, other_call: Call
) -> None:
    tag_id = call("create_tag", data={"name": "wegańskie"})["structuredContent"]["id"]

    result = other_call("update_tag", tag_id=tag_id, data={"name": "x"})

    assert "403" in error_text(result)
