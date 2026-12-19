"""The shape of every error the API answers: problem details (RFC 9457)."""

from pydantic import BaseModel, ConfigDict, Field


class Problem(BaseModel):
    """An error as RFC 9457 defines it, sent as application/problem+json.

    type identifies the problem: "about:blank" means nothing beyond the status code,
    and title is then the code's phrase ("Not Found"). detail explains this
    occurrence to a person; clients should not parse it.
    """

    type: str = "about:blank"
    title: str
    status: int
    detail: str | None = None


class InvalidField(BaseModel):
    """One reason a request failed validation: where, and what is wrong.

    pointer for the body, as a JSON Pointer (RFC 6901), e.g. "#/ingredients/0/unit";
    parameter and in for the query, the path, a header or a cookie.
    """

    model_config = ConfigDict(populate_by_name=True)

    detail: str
    pointer: str | None = None
    parameter: str | None = None
    in_: str | None = Field(default=None, alias="in")


class ValidationProblem(Problem):
    """422: errors lists every invalid field at once."""

    errors: list[InvalidField]
