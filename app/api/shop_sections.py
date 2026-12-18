from fastapi import APIRouter

from ..db import SessionDependency
from ..models import ShopSection
from ..schemas import ShopSectionPublic
from ..services import read_shop_sections

router = APIRouter(prefix="/shop-sections", tags=["shop-sections"])


@router.get("", response_model=list[ShopSectionPublic])
def get_shop_sections(session: SessionDependency) -> list[ShopSection]:
    """Shop sections in shopping-list order: by position, then by name."""

    return read_shop_sections(session)
