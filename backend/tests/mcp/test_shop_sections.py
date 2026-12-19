"""Shop section tools: admins write; what the bridge adds, not the REST rules again."""

from collections.abc import Callable
from typing import Any

from .helpers import Call, error_text


def test_get_shop_sections_equals_the_rest_endpoint(
    call: Call, admin_call: Call, rest_get: Callable[[str], Any]
) -> None:
    admin_call("create_shop_section", data={"name": "pieczywo"})

    assert call("get_shop_sections")["structuredContent"]["result"] == rest_get(
        "/shop-sections"
    )


def test_a_plain_user_cannot_write(call: Call) -> None:
    result = call("create_shop_section", data={"name": "nabiał"})

    assert "403" in error_text(result)


def test_update_shop_section_keeps_what_is_not_sent(admin_call: Call) -> None:
    section = admin_call("create_shop_section", data={"name": "pieczywo"})[
        "structuredContent"
    ]

    result = admin_call(
        "update_shop_section", section_id=section["id"], data={"position": 4}
    )

    updated = result["structuredContent"]
    assert (updated["position"], updated["name"]) == (4, "pieczywo")
