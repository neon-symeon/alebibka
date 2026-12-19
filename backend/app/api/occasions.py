from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request, Response, status

from ..db import SessionDependency
from ..models import Occasion
from ..schemas import OccasionCreate, OccasionMerge, OccasionPublic, OccasionUpdate
from ..services import (
    create_occasion,
    delete_occasion,
    merge_occasion,
    read_occasion,
    read_occasions,
    update_occasion,
)
from .dependencies import AdminUser
from .responses import ADMIN_RESPONSES, SERVICE_ERRORS, error_response, refused

router = APIRouter(prefix="/occasions", tags=["occasions"])

NOT_FOUND_RESPONSE = error_response(status.HTTP_404_NOT_FOUND, "Occasion not found")
CONFLICT_RESPONSE = error_response(
    status.HTTP_409_CONFLICT,
    "Name or address taken (letter case, spaces, dashes and Polish letters aside), "
    "or a recipe has the occasion",
)

OccasionId = Annotated[int, Path(description="Occasion id", ge=1)]


def not_found(occasion_id: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Occasion with id {occasion_id} not found.",
    )


@router.get("", response_model=list[OccasionPublic])
def get_occasions(session: SessionDependency) -> list[Occasion]:
    """Occasions in list order: by position, then by name; slugs feed ?occasion=."""

    return read_occasions(session)


@router.get(
    "/{occasion_id}", response_model=OccasionPublic, responses=NOT_FOUND_RESPONSE
)
def get_occasion(session: SessionDependency, occasion_id: OccasionId) -> Occasion:
    """One occasion; the address the Location header of POST points to."""

    occasion = read_occasion(session, occasion_id)
    if occasion is None: raise not_found(occasion_id)  # fmt: skip

    return occasion


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=OccasionPublic,
    responses=ADMIN_RESPONSES | CONFLICT_RESPONSE,
)
def post_occasion(
    session: SessionDependency,
    admin: AdminUser,
    data: OccasionCreate,
    request: Request,
    response: Response,
) -> Occasion:
    """Add an occasion, its slug made from the name; admins only."""

    try:
        occasion = create_occasion(session, data)
    except SERVICE_ERRORS as error:
        raise refused(error) from error

    # a path, not a full URL: behind the proxy the app does not know the scheme
    location = request.url_for("get_occasion", occasion_id=occasion.id)
    response.headers["Location"] = location.path

    return occasion


@router.patch(
    "/{occasion_id}",
    response_model=OccasionPublic,
    responses=ADMIN_RESPONSES | NOT_FOUND_RESPONSE | CONFLICT_RESPONSE,
)
def patch_occasion(
    session: SessionDependency,
    admin: AdminUser,
    occasion_id: OccasionId,
    data: OccasionUpdate,
) -> Occasion:
    """Rename an occasion, move it on the list or change its slug; admins only.

    Its recipes show the change at once. A new slug breaks old /okazje/ links.
    """

    try:
        occasion = update_occasion(session, occasion_id, data)
    except SERVICE_ERRORS as error:
        raise refused(error) from error

    if occasion is None: raise not_found(occasion_id)  # fmt: skip

    return occasion


@router.delete(
    "/{occasion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=ADMIN_RESPONSES | NOT_FOUND_RESPONSE | CONFLICT_RESPONSE,
)
def delete_occasion_endpoint(
    session: SessionDependency, admin: AdminUser, occasion_id: OccasionId
) -> None:
    """Delete an occasion no recipe has; admins only. Otherwise merge it."""

    try:
        deleted = delete_occasion(session, occasion_id)
    except SERVICE_ERRORS as error:
        raise refused(error) from error

    if not deleted: raise not_found(occasion_id)  # fmt: skip


@router.post(
    "/{occasion_id}/merge",
    response_model=OccasionPublic,
    responses=ADMIN_RESPONSES | NOT_FOUND_RESPONSE,
)
def post_occasion_merge(
    session: SessionDependency,
    admin: AdminUser,
    occasion_id: OccasionId,
    data: OccasionMerge,
) -> Occasion:
    """Merge an occasion into into_id: its recipes move there, then it goes.

    Answers the occasion that stays; admins only. 422 for an unknown into_id or
    the same id.
    """

    try:
        occasion = merge_occasion(session, occasion_id, data)
    except SERVICE_ERRORS as error:
        raise refused(error) from error

    if occasion is None: raise not_found(occasion_id)  # fmt: skip

    return occasion
