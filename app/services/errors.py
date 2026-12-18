"""Errors a service raises when a change is refused; routers map them to responses."""

from sqlalchemy.exc import IntegrityError
from sqlmodel import SQLModel


class ConflictError(Exception):
    """The change clashes with data already saved: a taken name, a record in use."""


class TakenError(ConflictError):
    """Another record has the name or the address, in some spelling."""


class InUseError(ConflictError):
    """Another record points at this one, so it cannot be deleted."""


class NameTakenError(TakenError):
    """The name is taken in another letter case; existing is the record that has it.

    The router shows it, so the front can offer the saved name instead.
    """

    def __init__(self, message: str, existing: SQLModel) -> None:
        super().__init__(message)
        self.existing = existing


class ForbiddenError(Exception):
    """The signed-in user may not change this record: not its author, not an admin."""


class UnknownReferenceError(Exception):
    """The data points at a record that does not exist, e.g. an unknown shop section."""


class ReferenceLoopError(Exception):
    """The change makes a record point at itself, e.g. an occasion merged into itself.

    Later also a recipe that uses itself through its sub-recipes.
    """


class PhotoTooLargeError(Exception):
    """The upload is bigger than the server takes, in bytes or in pixels."""


class UnsupportedPhotoError(Exception):
    """The upload is not a picture in one of the accepted formats."""


class NoPhotoError(Exception):
    """The recipe has no photo to delete."""


def constraint_name(error: IntegrityError) -> str | None:
    """The name of the constraint or index PostgreSQL reports, e.g. its fkey name.

    Read from the server's diagnostic field, not from the message text.
    """
    diag = getattr(error.orig, "diag", None)

    return getattr(diag, "constraint_name", None)
