"""Every error as problem details (RFC 9457): handlers for the app and its OpenAPI.

FastAPI answers {"detail": ...} by default, a string from HTTPException and a list
from validation. These handlers give every error one shape and the media type
application/problem+json, so a client (the front, Claude through MCP) reads one
format. Source: RFC 9457 and RFC 9110, read 2026-12-18.
"""

from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.routing import Match

from ..schemas import ValidationProblem

MEDIA_TYPE = "application/problem+json"

# methods an Allow header may list, in its order (RFC 9110 §9)
METHODS = ("DELETE", "GET", "HEAD", "OPTIONS", "PATCH", "POST", "PUT")

# Own problem types: only where one status code covers problems a client tells
# apart; everything else is about:blank. The URIs identify the type and need not
# open (RFC 9457 §3.1.1); documentation pages may come later.
PROBLEMS = "https://alebibka.pl/api/problems/"
ABOUT_BLANK = "about:blank"
VALIDATION = PROBLEMS + "validation"
UNKNOWN_REFERENCE = PROBLEMS + "unknown-reference"
REFERENCE_LOOP = PROBLEMS + "reference-loop"
TAKEN = PROBLEMS + "taken"
IN_USE = PROBLEMS + "in-use"

# a title stays the same for every occurrence of its type (RFC 9457 §3.1.3)
TITLES = {
    VALIDATION: "Invalid request",
    UNKNOWN_REFERENCE: "Unknown record",
    REFERENCE_LOOP: "Reference loop",
    TAKEN: "Name or address taken",
    IN_USE: "Record in use",
}

# RFC 9110 §15.5.2: a 401 MUST carry WWW-Authenticate with a challenge. Sign-in is a
# session cookie set after Google, for which no standard scheme exists, so the
# challenge names our own: "Cookie" with the realm. A personal token (agents) is a
# standard Bearer, so both challenges are listed.
WWW_AUTHENTICATE = 'Cookie realm="aleBibka", Bearer realm="aleBibka"'


class ProblemError(HTTPException):
    """An HTTPException with a problem type and extension members, e.g. existing."""

    def __init__(
        self,
        status_code: int,
        detail: str,
        problem_type: str = ABOUT_BLANK,
        *,
        headers: dict[str, str] | None = None,
        **extensions: Any,
    ) -> None:
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.problem_type = problem_type
        self.extensions = extensions


def problem_response(
    status: int,
    detail: str | None = None,
    problem_type: str = ABOUT_BLANK,
    headers: dict[str, str] | None = None,
    **extensions: Any,
) -> JSONResponse:
    """The response for one problem; title from the type, or the status phrase."""

    content: dict[str, Any] = {
        "type": problem_type,
        "title": TITLES.get(problem_type, HTTPStatus(status).phrase),
        "status": status,
    }
    if detail:
        content["detail"] = detail
    content |= extensions

    headers = dict(headers or {})
    if status == 401:
        headers.setdefault("WWW-Authenticate", WWW_AUTHENTICATE)

    return JSONResponse(content, status, headers=headers, media_type=MEDIA_TYPE)


async def http_error(request: Request, error: Exception) -> JSONResponse:
    """HTTPException, ours or Starlette's (404 for an unknown path, 405)."""

    assert isinstance(error, StarletteHTTPException)
    headers = dict(error.headers or {})
    if error.status_code == 405:
        headers["Allow"] = allowed_methods(request)
    detail = error.detail if isinstance(error.detail, str) else None
    if detail == HTTPStatus(error.status_code).phrase:  # Starlette's "Not Found"
        detail = None

    if isinstance(error, ProblemError):
        return problem_response(
            error.status_code,
            detail,
            error.problem_type,
            headers,
            **error.extensions,
        )
    return problem_response(error.status_code, detail, headers=headers)


async def validation_error(request: Request, error: Exception) -> JSONResponse:
    """422 listing every invalid field: a pointer into the body, or a parameter."""

    assert isinstance(error, RequestValidationError)
    fields = [invalid_field(item) for item in error.errors()]
    return problem_response(
        422,
        "The request has invalid fields; errors lists each of them.",
        VALIDATION,
        errors=fields,
    )


def invalid_field(item: dict[str, Any]) -> dict[str, str]:
    """One pydantic error as an errors entry.

    ("body", "ingredients", 0, "unit") -> pointer "#/ingredients/0/unit";
    ("query", "tag") -> parameter "tag" in "query". JSON that does not parse has
    no field to point at.
    """

    where, *path = item["loc"]
    if where != "body":
        return {"detail": item["msg"], "parameter": str(path[0]), "in": str(where)}
    if item["type"] == "json_invalid":
        return {"detail": item["msg"]}
    # RFC 6901: "~" and "/" inside a name are escaped as "~0" and "~1"
    parts = [str(part).replace("~", "~0").replace("/", "~1") for part in path]
    return {"detail": item["msg"], "pointer": "#/" + "/".join(parts)}


async def server_error(request: Request, error: Exception) -> JSONResponse:
    """500 without details: the traceback goes to the log, not to the client.

    RFC 9457 §5: problem details are no debugging tool and must not leak internals.
    """

    return problem_response(500)


def allowed_methods(request: Request) -> str:
    """Every method the path supports, for the Allow header of a 405.

    RFC 9110 §15.5.6: Allow MUST list the resource's methods. FastAPI makes one
    route per method and Starlette fills Allow from the first one that matches the
    path, so GET /recipes alone would hide POST /recipes. Each method is tried
    against the router through matches(), Starlette's public check, because
    FastAPI 0.168 nests included routers instead of listing their routes.
    """

    allowed = [
        method
        for method in METHODS
        if any(
            route.matches({**request.scope, "method": method})[0] is Match.FULL
            for route in request.app.router.routes
        )
    ]

    return ", ".join(allowed)


def install_problem_details(app: FastAPI) -> None:
    """Register the handlers and make OpenAPI describe errors as problem details."""

    app.add_exception_handler(StarletteHTTPException, http_error)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.add_exception_handler(Exception, server_error)

    generate = app.openapi

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            describe_problems(generate())
        return app.openapi_schema or {}

    app.openapi = openapi


def describe_problems(schema: dict[str, Any]) -> None:
    """Rewrite the generated OpenAPI: errors in application/problem+json, and 422 as
    ValidationProblem instead of FastAPI's HTTPValidationError.

    FastAPI adds its own 422 to every operation with parameters or a body, and an
    entry in responses would replace it only route by route.
    """

    components = schema.setdefault("components", {}).setdefault("schemas", {})
    problem_schema = ValidationProblem.model_json_schema(
        by_alias=True, ref_template="#/components/schemas/{model}"
    )
    components |= problem_schema.pop("$defs", {})
    components["ValidationProblem"] = problem_schema
    validation_ref = {"$ref": "#/components/schemas/ValidationProblem"}

    for operations in schema.get("paths", {}).values():
        for operation in operations.values():
            for code, response in operation.get("responses", {}).items():
                content = response.get("content", {})
                if (
                    not code.isdigit()
                    or int(code) < 400
                    or "application/json" not in content
                ):
                    continue
                media = content.pop("application/json")
                if code == "422":
                    media = {"schema": validation_ref}
                    response["description"] = (
                        "Invalid fields (errors lists them), or an unknown or "
                        "looping reference (type says which)"
                    )
                content[MEDIA_TYPE] = media

    for name in ("HTTPValidationError", "ValidationError"):
        components.pop(name, None)
