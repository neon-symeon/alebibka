from fastapi import APIRouter

from ..db import SessionDependency
from ..models import Tag
from ..schemas import TagPublic
from ..services import read_tags

router = APIRouter(prefix="/tags", tags=["tags"])


@router.get("", response_model=list[TagPublic])
def get_tags(session: SessionDependency) -> list[Tag]:
    """Every tag, sorted by name; names feed the ?tag= filter."""

    return read_tags(session)
