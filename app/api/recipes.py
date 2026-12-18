from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status
from pydantic import BeforeValidator

from ..db import SessionDependency
from ..models import Recipe
from ..models.types import to_nfc
from ..schemas import ErrorDetail, RecipePublic, RecipePublicWithIngredients
from ..services import read_recipe, read_recipes

router = APIRouter(prefix="/recipes", tags=["recipes"])

NOT_FOUND_RESPONSE: dict[int | str, dict[str, type[ErrorDetail] | str]] = {
    status.HTTP_404_NOT_FOUND: {"model": ErrorDetail, "description": "Recipe not found"}
}


@router.get("", response_model=list[RecipePublic])
def get_recipes(
    session: SessionDependency,
    occasion: Annotated[
        str | None,
        Query(description="Occasion slug, e.g. wigilia", examples=["wigilia"]),
    ] = None,
    # NFC as in the database: a name in NFD would match nothing
    tag: Annotated[
        str | None,
        BeforeValidator(to_nfc),
        Query(description="Tag name, e.g. bezGlutenu", examples=["bezGlutenu"]),
    ] = None,
    ingredient: Annotated[
        str | None,
        BeforeValidator(to_nfc),
        Query(
            description=(
                "Ingredient name, letter case and spaces ignored, e.g. buraki ćwikłowe"
            ),
            examples=["buraki ćwikłowe"],
        ),
    ] = None,
) -> list[Recipe]:
    """Recipes sorted by title; filters combine, e.g. ?occasion=wigilia&tag=bezGlutenu."""

    return read_recipes(session, occasion=occasion, tag=tag, ingredient=ingredient)


@router.get(
    "/{slug}",
    response_model=RecipePublicWithIngredients,
    responses=NOT_FOUND_RESPONSE,
)
def get_recipe(
    session: SessionDependency,
    slug: Annotated[
        str,
        Path(
            description="Recipe slug, e.g. barszcz-czerwony-na-zakwasie",
            examples=["barszcz-czerwony-na-zakwasie"],
        ),
    ],
) -> Recipe:
    """One recipe with its ingredient list; a line is a product or a sub-recipe."""

    recipe = read_recipe(session, slug)
    if recipe is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Recipe with slug {slug} not found.",
        )

    return recipe
