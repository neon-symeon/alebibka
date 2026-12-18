from ..models import IngredientBase


class IngredientPublic(IngredientBase):
    """A product as the front sees it: name and its shop section."""

    id: int
