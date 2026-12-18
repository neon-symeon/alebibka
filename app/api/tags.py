from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request, Response, status
from fastapi.responses import JSONResponse

from ..db import SessionDependency
from ..models import Tag
from ..schemas import TagConflict, TagCreate, TagPublic, TagUpdate
from ..services import (
    NameTakenError,
    create_tag,
    delete_tag,
    read_tag,
    read_tags,
    update_tag,
)
from .dependencies import CurrentUser
from .responses import (
    AUTHOR_RESPONSES,
    SERVICE_ERRORS,
    SIGNED_IN_RESPONSE,
    ErrorResponses,
    error_response,
    refused,
)

router = APIRouter(prefix="/tags", tags=["tags"])

NOT_FOUND_RESPONSE = error_response(status.HTTP_404_NOT_FOUND, "Tag not found")
# a taken name answers with the saved tag (TagConflict); a tag in use, with the
# plain ErrorDetail: OpenAPI keeps one model per code, so it shows the richer one
NAME_TAKEN_RESPONSE: ErrorResponses = {
    status.HTTP_409_CONFLICT: {
        "model": TagConflict,
        "description": "Name taken in any letter case (existing is the saved tag), "
        "or a recipe uses the tag (detail only)",
    }
}

TagId = Annotated[int, Path(description="Tag id", ge=1)]


def not_found(tag_id: int) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Tag with id {tag_id} not found.",
    )


def name_taken(error: NameTakenError) -> JSONResponse:
    """409 with the tag already saved, so the front can offer it instead."""

    body = TagConflict(
        detail=str(error), existing=TagPublic.model_validate(error.existing)
    )
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content=body.model_dump())


@router.get("", response_model=list[TagPublic])
def get_tags(session: SessionDependency) -> list[Tag]:
    """Every tag, sorted by name; names feed the ?tag= filter."""

    return read_tags(session)


@router.get("/{tag_id}", response_model=TagPublic, responses=NOT_FOUND_RESPONSE)
def get_tag(session: SessionDependency, tag_id: TagId) -> Tag:
    """One tag; the address the Location header of POST points to."""

    tag = read_tag(session, tag_id)
    if tag is None: raise not_found(tag_id)  # fmt: skip

    return tag


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=TagPublic,
    responses=SIGNED_IN_RESPONSE | NAME_TAKEN_RESPONSE,
)
def post_tag(
    session: SessionDependency,
    user: CurrentUser,
    data: TagCreate,
    request: Request,
    response: Response,
) -> Tag | JSONResponse:
    """Add a tag; anyone signed in, who becomes its author."""

    try:
        tag = create_tag(session, data, user)
    except NameTakenError as error:
        return name_taken(error)
    except SERVICE_ERRORS as error:
        raise refused(error) from error

    # a path, not a full URL: behind the proxy the app does not know the scheme
    location = request.url_for("get_tag", tag_id=tag.id)
    response.headers["Location"] = location.path

    return tag


@router.patch(
    "/{tag_id}",
    response_model=TagPublic,
    responses=AUTHOR_RESPONSES | NOT_FOUND_RESPONSE | NAME_TAKEN_RESPONSE,
)
def patch_tag(
    session: SessionDependency, user: CurrentUser, tag_id: TagId, data: TagUpdate
) -> Tag | JSONResponse:
    """Rename a tag; its author or an admin."""

    try:
        tag = update_tag(session, tag_id, data, user)
    except NameTakenError as error:
        return name_taken(error)
    except SERVICE_ERRORS as error:
        raise refused(error) from error

    if tag is None: raise not_found(tag_id)  # fmt: skip

    return tag


@router.delete(
    "/{tag_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=AUTHOR_RESPONSES
    | NOT_FOUND_RESPONSE
    | error_response(status.HTTP_409_CONFLICT, "A recipe uses the tag"),
)
def delete_tag_endpoint(
    session: SessionDependency, user: CurrentUser, tag_id: TagId
) -> None:
    """Delete a tag no recipe has; its author or an admin."""

    try:
        deleted = delete_tag(session, tag_id, user)
    except SERVICE_ERRORS as error:
        raise refused(error) from error

    if not deleted: raise not_found(tag_id)  # fmt: skip
