from sqlalchemy import collate
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from ..db import POLISH_COLLATION
from ..models import ShopSection
from ..schemas import ShopSectionCreate, ShopSectionUpdate
from .errors import InUseError, TakenError, constraint_name


def read_shop_sections(session: Session) -> list[ShopSection]:
    """Shop sections in shopping-list order: by position, then by name in Polish order.

    The data migration gives every section position 0, so the name decides at first.
    """

    statement = select(ShopSection).order_by(
        col(ShopSection.position), collate(col(ShopSection.name), POLISH_COLLATION)
    )

    return list(session.exec(statement).all())


def read_shop_section(session: Session, section_id: int) -> ShopSection | None:
    """The shop section with this id, or None."""

    return session.get(ShopSection, section_id)


def create_shop_section(session: Session, data: ShopSectionCreate) -> ShopSection:
    """Save a new section; ConflictError when the name is taken, in any letter case."""

    section = ShopSection.model_validate(data)
    session.add(section)
    _commit(session, section.name)
    session.refresh(section)

    return section


def update_shop_section(
    session: Session, section_id: int, data: ShopSectionUpdate
) -> ShopSection | None:
    """Change the fields sent; None when there is no such section."""

    section = session.get(ShopSection, section_id)
    if section is None:
        return None

    section.sqlmodel_update(data.model_dump(exclude_unset=True))
    session.add(section)
    _commit(session, section.name)
    session.refresh(section)

    return section


def delete_shop_section(session: Session, section_id: int) -> bool:
    """Delete the section; False when there is none, ConflictError when in use."""

    section = session.get(ShopSection, section_id)
    if section is None:
        return False

    session.delete(section)
    _commit(session, section.name)

    return True


def _commit(session: Session, name: str) -> None:
    """Commit, turning the database's refusals into ConflictError.

    The unique index decides whether a name is taken, so no query before the write
    can drift from it. After the error PostgreSQL refuses every further statement in
    the transaction, hence the rollback.
    """

    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        match constraint_name(error):
            case "uq_shop_sections_name_lower":
                raise TakenError(f"Shop section {name} already exists.") from error
            case "ingredients_section_id_fkey":
                raise InUseError(
                    f"Shop section {name} has ingredients; move them first."
                ) from error
            case _:
                raise
