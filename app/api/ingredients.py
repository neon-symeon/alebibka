from fastapi import APIRouter

from ..db import SessionDependency
from ..models import Ingredient
from ..schemas import IngredientPublic
from ..services import read_ingredients

router = APIRouter(prefix="/ingredients", tags=["ingredients"])


@router.get("", response_model=list[IngredientPublic])
def get_ingredients(session: SessionDependency) -> list[Ingredient]:
    """Every product, sorted by name; names feed the ?ingredient= filter."""

    return read_ingredients(session)
