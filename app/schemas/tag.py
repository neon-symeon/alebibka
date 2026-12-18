from ..models import TagBase
from .error import ErrorDetail


class TagCreate(TagBase):
    """A new tag: its name, turned into camelCase ("bez glutenu" -> "bezGlutenu").

    No user_id: the service takes the author from the session, never from the client.
    """


class TagPublic(TagBase):
    """A tag as the front sees it: name and who added it."""

    id: int
    # the front shows "change" and "delete" only to the author (or an admin)
    user_id: int


class TagUpdate(TagBase):
    """PATCH: the name is a tag's only field, so it is required; null is rejected."""


class TagConflict(ErrorDetail):
    """409 when the name is taken in another letter case: the tag already saved.

    The front can offer it instead: "bezglutenu" -> use the existing "bezGlutenu".
    """

    existing: TagPublic
