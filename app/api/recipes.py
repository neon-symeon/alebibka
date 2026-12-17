from typing import Annotated

from fastapi import APIRouter, Query

from ..db import SessionDependency
from ..models import Recipe
from ..schemas import RecipePublic
from ..services import read_recipes

router = APIRouter(prefix="/recipes", tags=["recipes"])


@router.get("", response_model=list[RecipePublic])
def get_recipes(
    session: SessionDependency,
    occasion: Annotated[
        str | None,
        Query(description="Occasion slug, e.g. wigilia", examples=["wigilia"]),
    ] = None,
) -> list[Recipe]:
    """Recipes sorted by title: ?occasion=wigilia shows only those for Wigilia."""

    return read_recipes(session, occasion)
