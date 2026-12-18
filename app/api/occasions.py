from fastapi import APIRouter

from ..db import SessionDependency
from ..models import Occasion
from ..schemas import OccasionPublic
from ..services import read_occasions

router = APIRouter(prefix="/occasions", tags=["occasions"])


@router.get("", response_model=list[OccasionPublic])
def get_occasions(session: SessionDependency) -> list[Occasion]:
    """Every occasion, sorted by name; slugs feed the ?occasion= filter."""

    return read_occasions(session)
