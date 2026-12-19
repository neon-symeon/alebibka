from ..models import User
from .errors import ForbiddenError


def ensure_author_or_admin(user: User, author_id: int) -> None:
    """Let the author or an admin through; ForbiddenError for anyone else.

    One rule for ingredients, tags and recipes ("Uprawnienia" in api.md), so it
    lives in one place.
    """

    if user.is_admin or user.id == author_id:
        return

    raise ForbiddenError("Only the author or an admin may change this.")
