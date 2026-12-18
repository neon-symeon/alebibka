"""Errors a service raises when the database refuses a change; routers map them."""

from sqlalchemy.exc import IntegrityError


class ConflictError(Exception):
    """The change clashes with data already saved: a taken name, a record in use."""


def constraint_name(error: IntegrityError) -> str | None:
    """The name of the constraint or index PostgreSQL reports, e.g. its fkey name.

    Read from the server's diagnostic field, not from the message text.
    """
    diag = getattr(error.orig, "diag", None)

    return getattr(diag, "constraint_name", None)
