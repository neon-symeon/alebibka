from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request, Response, status

from ..db import SessionDependency
from ..models import ShopSection
from ..schemas import (
    ErrorDetail,
    ShopSectionCreate,
    ShopSectionPublic,
    ShopSectionUpdate,
)
from ..services import (
    ConflictError,
    create_shop_section,
    delete_shop_section,
    read_shop_section,
    read_shop_sections,
    update_shop_section,
)
from .dependencies import AdminUser

router = APIRouter(prefix="/shop-sections", tags=["shop-sections"])

ErrorResponses = dict[int | str, dict[str, type[ErrorDetail] | str]]

NOT_FOUND_RESPONSE: ErrorResponses = {
    status.HTTP_404_NOT_FOUND: {
        "model": ErrorDetail,
        "description": "Shop section not found",
    }
}
ADMIN_RESPONSES: ErrorResponses = {
    status.HTTP_401_UNAUTHORIZED: {
        "model": ErrorDetail,
        "description": "Not signed in",
    },
    status.HTTP_403_FORBIDDEN: {"model": ErrorDetail, "description": "Not an admin"},
}
CONFLICT_RESPONSE: ErrorResponses = {
    status.HTTP_409_CONFLICT: {
        "model": ErrorDetail,
        "description": "Name taken, or the section still has ingredients",
    }
}

SectionId = Annotated[int, Path(description="Shop section id", ge=1)]


def not_found(section_id: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Shop section with id {section_id} not found.",
    )


def conflict(error: ConflictError) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error))


@router.get("", response_model=list[ShopSectionPublic])
def get_shop_sections(session: SessionDependency) -> list[ShopSection]:
    """Shop sections in shopping-list order: by position, then by name."""

    return read_shop_sections(session)


@router.get(
    "/{section_id}", response_model=ShopSectionPublic, responses=NOT_FOUND_RESPONSE
)
def get_shop_section(session: SessionDependency, section_id: SectionId) -> ShopSection:
    """One shop section; the address the Location header of POST points to."""

    section = read_shop_section(session, section_id)
    if section is None: raise not_found(section_id)  # fmt: skip

    return section


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ShopSectionPublic,
    responses=ADMIN_RESPONSES | CONFLICT_RESPONSE,
)
def post_shop_section(
    session: SessionDependency,
    admin: AdminUser,
    data: ShopSectionCreate,
    request: Request,
    response: Response,
) -> ShopSection:
    """Add a shop section; admins only."""

    try:
        section = create_shop_section(session, data)
    except ConflictError as error:
        raise conflict(error) from error

    # a path, not a full URL: behind the proxy the app does not know the scheme
    location = request.url_for("get_shop_section", section_id=section.id)
    response.headers["Location"] = location.path

    return section


@router.patch(
    "/{section_id}",
    response_model=ShopSectionPublic,
    responses=ADMIN_RESPONSES | NOT_FOUND_RESPONSE | CONFLICT_RESPONSE,
)
def patch_shop_section(
    session: SessionDependency,
    admin: AdminUser,
    section_id: SectionId,
    data: ShopSectionUpdate,
) -> ShopSection:
    """Rename a shop section or move it on the shopping list; admins only."""

    try:
        section = update_shop_section(session, section_id, data)
    except ConflictError as error:
        raise conflict(error) from error

    if section is None: raise not_found(section_id)  # fmt: skip

    return section


@router.delete(
    "/{section_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=ADMIN_RESPONSES | NOT_FOUND_RESPONSE | CONFLICT_RESPONSE,
)
def delete_shop_section_endpoint(
    session: SessionDependency, admin: AdminUser, section_id: SectionId
) -> None:
    """Delete a shop section that no ingredient uses; admins only."""

    try:
        deleted = delete_shop_section(session, section_id)
    except ConflictError as error:
        raise conflict(error) from error

    if not deleted: raise not_found(section_id)  # fmt: skip
