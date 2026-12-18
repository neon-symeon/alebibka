from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, Request, Response, status
from pydantic import BeforeValidator

from ..db import SessionDependency
from ..models import Recipe
from ..models.types import to_nfc
from ..schemas import (
    RecipeCreate,
    RecipePublic,
    RecipePublicWithIngredients,
    RecipeUpdate,
)
from ..services import (
    create_recipe,
    delete_recipe,
    read_recipe,
    read_recipes,
    update_recipe,
)
from .dependencies import CurrentUser
from .responses import (
    AUTHOR_RESPONSES,
    SERVICE_ERRORS,
    SIGNED_IN_RESPONSE,
    error_response,
    refused,
)

router = APIRouter(prefix="/recipes", tags=["recipes"])

NOT_FOUND_RESPONSE = error_response(status.HTTP_404_NOT_FOUND, "Recipe not found")
CONFLICT_RESPONSE = error_response(
    status.HTTP_409_CONFLICT,
    "Address taken (send a slug), or another recipe uses this one as a sub-recipe",
)

RecipeSlug = Annotated[
    str,
    Path(
        description="Recipe slug, e.g. barszcz-czerwony-na-zakwasie",
        examples=["barszcz-czerwony-na-zakwasie"],
    ),
]


def not_found(slug: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Recipe with slug {slug} not found.",
    )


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
def get_recipe(session: SessionDependency, slug: RecipeSlug) -> Recipe:
    """One recipe with its ingredient list; a line is a product or a sub-recipe."""

    recipe = read_recipe(session, slug)
    if recipe is None: raise not_found(slug)  # fmt: skip

    return recipe


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=RecipePublicWithIngredients,
    responses=SIGNED_IN_RESPONSE | CONFLICT_RESPONSE,
)
def post_recipe(
    session: SessionDependency,
    user: CurrentUser,
    data: RecipeCreate,
    request: Request,
    response: Response,
) -> Recipe:
    """Add a recipe with its ingredient list, tags and occasions; any signed-in user.

    A line points at a product by ingredient_id or at a recipe by its slug
    (sub_recipe). kg, dag and l are saved as g and ml. Tags by name: a saved one in
    any letter case is used, a new one is added. Occasions by slug. 422 for an
    unknown product, sub-recipe or occasion.
    """

    try:
        recipe = create_recipe(session, data, user)
    except SERVICE_ERRORS as error:
        raise refused(error) from error

    # a path, not a full URL: behind the proxy the app does not know the scheme
    response.headers["Location"] = request.url_for("get_recipe", slug=recipe.slug).path

    return recipe


@router.patch(
    "/{slug}",
    response_model=RecipePublicWithIngredients,
    responses=AUTHOR_RESPONSES | NOT_FOUND_RESPONSE | CONFLICT_RESPONSE,
)
def patch_recipe(
    session: SessionDependency, user: CurrentUser, slug: RecipeSlug, data: RecipeUpdate
) -> Recipe:
    """Change a recipe; its author or an admin. A list sent replaces the whole list.

    A new slug breaks old /przepisy/ links. 422 when a sub-recipe would make a loop
    (A uses B, B uses A).
    """

    try:
        recipe = update_recipe(session, slug, data, user)
    except SERVICE_ERRORS as error:
        raise refused(error) from error

    if recipe is None: raise not_found(slug)  # fmt: skip

    return recipe


@router.delete(
    "/{slug}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=AUTHOR_RESPONSES | NOT_FOUND_RESPONSE | CONFLICT_RESPONSE,
)
def delete_recipe_endpoint(
    session: SessionDependency, user: CurrentUser, slug: RecipeSlug
) -> None:
    """Delete a recipe no other recipe uses; its author or an admin."""

    try:
        deleted = delete_recipe(session, slug, user)
    except SERVICE_ERRORS as error:
        raise refused(error) from error

    if not deleted: raise not_found(slug)  # fmt: skip
