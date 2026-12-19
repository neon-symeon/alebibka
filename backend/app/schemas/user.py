from ..models import UserBase


class UserPublic(UserBase):
    """What the front sees about the signed-in user: no google_sub."""

    id: int
    is_admin: bool
