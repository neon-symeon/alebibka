"""Error responses shared by the routers: their OpenAPI entries and the mapping of
the services' refusals to problems (RFC 9457, app/api/problems.py)."""

from fastapi import status
from pydantic import BaseModel

from ..schemas import Problem
from ..services import (
    ConflictError,
    ForbiddenError,
    InUseError,
    ReferenceLoopError,
    TakenError,
    UnknownReferenceError,
)
from .problems import (
    IN_USE,
    REFERENCE_LOOP,
    TAKEN,
    UNKNOWN_REFERENCE,
    ProblemError,
)

ErrorResponses = dict[int | str, dict[str, type[BaseModel] | str]]


def error_response(code: int, description: str) -> ErrorResponses:
    """One OpenAPI entry: the status code with Problem's shape."""

    return {code: {"model": Problem, "description": description}}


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


def refused(error: Exception) -> ProblemError:
    """The service's refusal as a problem: 403, 409 or 422, with its type.

    The 422s share the validation errors' entry in OpenAPI (app/api/problems.py);
    their type tells an unknown record from a loop.
    """

    match error:
        case ForbiddenError():
            return ProblemError(status.HTTP_403_FORBIDDEN, str(error))
        case TakenError():
            return ProblemError(status.HTTP_409_CONFLICT, str(error), TAKEN)
        case InUseError():
            return ProblemError(status.HTTP_409_CONFLICT, str(error), IN_USE)
        case ConflictError():
            return ProblemError(status.HTTP_409_CONFLICT, str(error))
        case ReferenceLoopError():
            code = status.HTTP_422_UNPROCESSABLE_CONTENT
            return ProblemError(code, str(error), REFERENCE_LOOP)
        case _:
            code = status.HTTP_422_UNPROCESSABLE_CONTENT
            return ProblemError(code, str(error), UNKNOWN_REFERENCE)
