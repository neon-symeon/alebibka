"""Every error as problem details (RFC 9457), with the headers RFC 9110 requires.

The shape of each service refusal (403, 409, 422 with its type) is tested with its
resource; here the handlers themselves and the OpenAPI description.
"""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app import app
from app.api.problems import invalid_field
from app.models import Ingredient, Recipe, User

PROBLEM = "application/problem+json"
PROBLEMS = "https://alebibka.pl/api/problems/"

SignIn = Callable[[User], None]


def test_unknown_path_is_a_404_problem(client: TestClient) -> None:
    response = client.get("/api/v1/nie-ma")

    assert response.status_code == 404
    assert response.headers["content-type"] == PROBLEM
    # Starlette's detail "Not Found" only repeats the title, so it is left out
    assert response.json() == {
        "type": "about:blank",
        "title": "Not Found",
        "status": 404,
    }


def test_401_names_the_cookie_challenge(client: TestClient) -> None:
    """RFC 9110 §15.5.2: a 401 MUST carry WWW-Authenticate."""
    response = client.post("/api/v1/recipes", json={"title": "Kutia"})

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == (
        'Cookie realm="aleBibka", Bearer realm="aleBibka"'
    )
    assert response.json() == {
        "type": "about:blank",
        "title": "Unauthorized",
        "status": 401,
        "detail": "Not signed in",
    }


@pytest.mark.parametrize(
    ("path", "allowed"),
    [
        ("/api/v1/recipes", "GET, POST"),
        ("/api/v1/recipes/barszcz", "DELETE, GET, PATCH"),
        ("/api/health", "GET"),
        # Starlette's own route for the docs answers HEAD too
        ("/api/openapi.json", "GET, HEAD"),
    ],
)
def test_405_lists_every_method_of_the_path(
    client: TestClient, path: str, allowed: str
) -> None:
    """RFC 9110 §15.5.6: Allow MUST list them all, not those of one route."""
    response = client.put(path)

    assert response.status_code == 405
    assert response.headers["allow"] == allowed
    assert response.headers["content-type"] == PROBLEM


def test_invalid_body_points_at_every_field(
    client: TestClient, sign_in_as: SignIn, user: User
) -> None:
    sign_in_as(user)

    response = client.post(
        "/api/v1/recipes",
        json={
            "title": "",
            "servings": 0,
            "ingredients": [{"ingredient_id": 1, "unit": "x" * 31}],
        },
    )

    assert response.status_code == 422
    assert response.headers["content-type"] == PROBLEM
    body = response.json()
    assert body["type"] == PROBLEMS + "validation"
    assert body["title"] == "Invalid request"
    assert [error["pointer"] for error in body["errors"]] == [
        "#/title",
        "#/servings",
        "#/ingredients/0/unit",
    ]
    assert all(error["detail"] for error in body["errors"])


def test_whole_body_missing_points_at_the_root(
    client: TestClient, sign_in_as: SignIn, user: User
) -> None:
    sign_in_as(user)

    response = client.post("/api/v1/recipes")

    assert [error["pointer"] for error in response.json()["errors"]] == ["#/"]


def test_body_that_is_not_json_has_no_pointer(
    client: TestClient, sign_in_as: SignIn, user: User
) -> None:
    sign_in_as(user)

    response = client.post(
        "/api/v1/recipes",
        content=b'{"title": ',
        headers={"content-type": "application/json"},
    )

    assert response.status_code == 422
    assert "pointer" not in response.json()["errors"][0]


def test_invalid_parameter_is_named_with_its_place(client: TestClient) -> None:
    response = client.get("/api/v1/occasions/abc")

    assert response.status_code == 422
    errors = response.json()["errors"]
    assert [(e["parameter"], e["in"]) for e in errors] == [("occasion_id", "path")]


def test_a_refusal_carries_its_problem_type(
    client: TestClient, sign_in_as: SignIn, user: User, barszcz: Recipe
) -> None:
    sign_in_as(user)

    response = client.delete("/api/v1/recipes/zakwas-buraczany")

    assert response.status_code == 409
    assert response.headers["content-type"] == PROBLEM
    assert response.json()["type"] == PROBLEMS + "in-use"
    assert response.json()["title"] == "Record in use"


@pytest.mark.parametrize(
    ("ingredients", "problem"),
    [
        ([{"ingredient_id": 999_999}], "unknown-reference"),
        ([{"sub_recipe": "barszcz-czerwony-na-zakwasie"}], "reference-loop"),
    ],
    ids=["unknown", "loop"],
)
def test_the_type_tells_the_service_422s_apart(
    client: TestClient,
    sign_in_as: SignIn,
    user: User,
    barszcz: Recipe,
    ingredients: list,
    problem: str,
) -> None:
    sign_in_as(user)

    response = client.patch(
        "/api/v1/recipes/zakwas-buraczany", json={"ingredients": ingredients}
    )

    assert response.status_code == 422
    assert response.json()["type"] == PROBLEMS + problem
    assert "errors" not in response.json()


def test_a_taken_name_is_a_taken_problem(
    client: TestClient, sign_in_as: SignIn, user: User, buraki: Ingredient
) -> None:
    sign_in_as(user)

    response = client.post("/api/v1/ingredients", json={"name": "Buraki ćwikłowe"})

    assert response.status_code == 409
    assert response.json()["type"] == PROBLEMS + "taken"


def test_server_error_is_a_500_problem_without_internals(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RFC 9457 §5: no traceback or message for the client; the log keeps them."""

    def broken(*args: object) -> None:
        raise RuntimeError("password=secret in a stack trace")

    monkeypatch.setattr("app.api.tags.read_tags", broken)
    # the client fixture's session override stays; this client returns the 500
    with TestClient(app, raise_server_exceptions=False) as failing:
        response = failing.get("/api/v1/tags")

    assert response.status_code == 500
    assert response.headers["content-type"] == PROBLEM
    assert response.json() == {
        "type": "about:blank",
        "title": "Internal Server Error",
        "status": 500,
    }


# --- OpenAPI ---


def test_openapi_describes_every_error_as_problem_details(client: TestClient) -> None:
    schema = client.get("/api/openapi.json").json()

    errors = [
        (path, method, code, response)
        for path, operations in schema["paths"].items()
        for method, operation in operations.items()
        for code, response in operation["responses"].items()
        if int(code) >= 400
    ]
    assert errors
    for path, method, code, response in errors:
        assert list(response["content"]) == [PROBLEM], (path, method, code)


def test_openapi_shows_422_as_validation_problem(client: TestClient) -> None:
    schema = client.get("/api/openapi.json").json()

    post = schema["paths"]["/api/v1/recipes"]["post"]["responses"]["422"]
    assert post["content"][PROBLEM]["schema"] == {
        "$ref": "#/components/schemas/ValidationProblem"
    }
    components = schema["components"]["schemas"]
    assert "HTTPValidationError" not in components
    assert "in" in components["InvalidField"]["properties"]


def test_pointer_escapes_tilde_and_slash() -> None:
    """RFC 6901: "~" becomes "~0", "/" becomes "~1"; no field of ours has them yet."""
    item = {
        "loc": ("body", "a/b", 0, "c~d"),
        "msg": "Field required",
        "type": "missing",
    }

    assert invalid_field(item) == {
        "detail": "Field required",
        "pointer": "#/a~1b/0/c~0d",
    }
