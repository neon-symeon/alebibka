"""Occasion tools: admins write; what the bridge adds, not the REST rules again."""

from collections.abc import Callable
from typing import Any

from .helpers import Call, error_text


def test_get_occasions_equals_the_rest_endpoint(
    call: Call, admin_call: Call, rest_get: Callable[[str], Any]
) -> None:
    admin_call("create_occasion", data={"name": "Wigilia"})

    assert call("get_occasions")["structuredContent"]["result"] == rest_get(
        "/occasions"
    )


def test_a_plain_user_cannot_write(call: Call) -> None:
    result = call("create_occasion", data={"name": "Wielkanoc"})

    assert "403" in error_text(result)


def test_update_occasion_keeps_what_is_not_sent(admin_call: Call) -> None:
    occasion = admin_call("create_occasion", data={"name": "Wigilia"})[
        "structuredContent"
    ]

    result = admin_call(
        "update_occasion", occasion_id=occasion["id"], data={"position": 3}
    )

    updated = result["structuredContent"]
    assert (updated["position"], updated["name"], updated["slug"]) == (
        3,
        "Wigilia",
        "wigilia",
    )


def test_merge_moves_the_recipes_to_the_occasion_that_stays(
    call: Call, admin_call: Call
) -> None:
    old = admin_call("create_occasion", data={"name": "Święta"})["structuredContent"]
    kept = admin_call("create_occasion", data={"name": "Boże Narodzenie"})[
        "structuredContent"
    ]
    call("create_recipe", data={"title": "Barszcz", "occasions": ["swieta"]})

    merged = admin_call(
        "merge_occasion", occasion_id=old["id"], data={"into_id": kept["id"]}
    )

    assert merged["structuredContent"]["id"] == kept["id"]
    found = call("get_recipes", occasion="boze-narodzenie")["structuredContent"]
    assert [row["slug"] for row in found["result"]] == ["barszcz"]
