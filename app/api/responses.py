"""Error responses shared by the routers: their OpenAPI entries and the mapping of
the services' refusals to status codes."""

from fastapi import HTTPException, status

from ..schemas import ErrorDetail
from ..services import (
    ConflictError,
    ForbiddenError,
    ReferenceLoopError,
    UnknownReferenceError,
)

ErrorResponses = dict[int | str, dict[str, type[ErrorDetail] | str]]


def error_response(code: int, description: str) -> ErrorResponses:
    """One OpenAPI entry: the status code with ErrorDetail's shape."""

    return {code: {"model": ErrorDetail, "description": description}}


SIGNED_IN_RESPONSE = error_response(status.HTTP_401_UNAUTHORIZED, "Not signed in")
ADMIN_RESPONSES = SIGNED_IN_RESPONSE | error_response(
    status.HTTP_403_FORBIDDEN, "Not an admin"
)
AUTHOR_RESPONSES = SIGNED_IN_RESPONSE | error_response(
    status.HTTP_403_FORBIDDEN, "Neither the author nor an admin"
)

# what a service raises when it refuses a change; refused() maps each to a code
SERVICE_ERRORS = (
    ForbiddenError,
    ConflictError,
    UnknownReferenceError,
    ReferenceLoopError,
)


def refused(error: Exception) -> HTTPException:
    """The service's refusal as a response: 403, 409 or 422.

    422 for an unknown record or one pointing at itself. The 422 is left out of the
    routers' responses: it would replace the validation errors' schema in OpenAPI.
    """

    match error:
        case ForbiddenError():
            code = status.HTTP_403_FORBIDDEN
        case ConflictError():
            code = status.HTTP_409_CONFLICT
        case _:
            code = status.HTTP_422_UNPROCESSABLE_CONTENT
    return HTTPException(status_code=code, detail=str(error))
