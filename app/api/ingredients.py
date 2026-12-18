from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request, Response, status

from ..db import SessionDependency
from ..models import Ingredient
from ..schemas import ErrorDetail, IngredientCreate, IngredientPublic, IngredientUpdate
from ..services import (
    ConflictError,
    ForbiddenError,
    UnknownReferenceError,
    create_ingredient,
    delete_ingredient,
    read_ingredient,
    read_ingredients,
    update_ingredient,
)
from .dependencies import CurrentUser

router = APIRouter(prefix="/ingredients", tags=["ingredients"])

ErrorResponses = dict[int | str, dict[str, type[ErrorDetail] | str]]

NOT_FOUND_RESPONSE: ErrorResponses = {
    status.HTTP_404_NOT_FOUND: {
        "model": ErrorDetail,
        "description": "Ingredient not found",
    }
}
SIGNED_IN_RESPONSE: ErrorResponses = {
    status.HTTP_401_UNAUTHORIZED: {"model": ErrorDetail, "description": "Not signed in"}
}
AUTHOR_RESPONSES: ErrorResponses = SIGNED_IN_RESPONSE | {
    status.HTTP_403_FORBIDDEN: {
        "model": ErrorDetail,
        "description": "Neither the author nor an admin",
    }
}
CONFLICT_RESPONSE: ErrorResponses = {
    status.HTTP_409_CONFLICT: {
        "model": ErrorDetail,
        "description": "Name taken, or a recipe uses the ingredient",
    }
}

IngredientId = Annotated[int, Path(description="Ingredient id", ge=1)]


def not_found(ingredient_id: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Ingredient with id {ingredient_id} not found.",
    )


def refused(error: Exception) -> HTTPException:
    """The service's refusal as a response: 403, 409, or 422 for an unknown section."""

    match error:
        case ForbiddenError():
            code = status.HTTP_403_FORBIDDEN
        case ConflictError():
            code = status.HTTP_409_CONFLICT
        case _:
            code = status.HTTP_422_UNPROCESSABLE_CONTENT
    return HTTPException(status_code=code, detail=str(error))


SERVICE_ERRORS = (ForbiddenError, ConflictError, UnknownReferenceError)


@router.get("", response_model=list[IngredientPublic])
def get_ingredients(session: SessionDependency) -> list[Ingredient]:
    """Every product, sorted by name; names feed the ?ingredient= filter."""

    return read_ingredients(session)


@router.get(
    "/{ingredient_id}", response_model=IngredientPublic, responses=NOT_FOUND_RESPONSE
)
def get_ingredient(
    session: SessionDependency, ingredient_id: IngredientId
) -> Ingredient:
    """One product; the address the Location header of POST points to."""

    ingredient = read_ingredient(session, ingredient_id)
    if ingredient is None: raise not_found(ingredient_id)  # fmt: skip

    return ingredient


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=IngredientPublic,
    responses=SIGNED_IN_RESPONSE | CONFLICT_RESPONSE,
)
def post_ingredient(
    session: SessionDependency,
    user: CurrentUser,
    data: IngredientCreate,
    request: Request,
    response: Response,
) -> Ingredient:
    """Add a product; anyone signed in, who becomes its author."""

    try:
        ingredient = create_ingredient(session, data, user)
    except SERVICE_ERRORS as error:
        raise refused(error) from error

    # a path, not a full URL: behind the proxy the app does not know the scheme
    location = request.url_for("get_ingredient", ingredient_id=ingredient.id)
    response.headers["Location"] = location.path

    return ingredient


@router.patch(
    "/{ingredient_id}",
    response_model=IngredientPublic,
    responses=AUTHOR_RESPONSES | NOT_FOUND_RESPONSE | CONFLICT_RESPONSE,
)
def patch_ingredient(
    session: SessionDependency,
    user: CurrentUser,
    ingredient_id: IngredientId,
    data: IngredientUpdate,
) -> Ingredient:
    """Rename a product or move it to another shop section; its author or an admin."""

    try:
        ingredient = update_ingredient(session, ingredient_id, data, user)
    except SERVICE_ERRORS as error:
        raise refused(error) from error

    if ingredient is None: raise not_found(ingredient_id)  # fmt: skip

    return ingredient


@router.delete(
    "/{ingredient_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=AUTHOR_RESPONSES | NOT_FOUND_RESPONSE | CONFLICT_RESPONSE,
)
def delete_ingredient_endpoint(
    session: SessionDependency, user: CurrentUser, ingredient_id: IngredientId
) -> None:
    """Delete a product no recipe uses; its author or an admin."""

    try:
        deleted = delete_ingredient(session, ingredient_id, user)
    except SERVICE_ERRORS as error:
        raise refused(error) from error

    if not deleted: raise not_found(ingredient_id)  # fmt: skip
