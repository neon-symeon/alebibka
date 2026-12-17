from ..models import RecipeBase


class RecipePublic(RecipeBase):
    """A recipe as the front sees it in list: no owner, no timestamps."""

    id: int
