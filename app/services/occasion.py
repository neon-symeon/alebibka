from sqlalchemy import collate
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from ..db import POLISH_COLLATION
from ..models import Occasion, RecipeOccasion
from ..schemas import OccasionCreate, OccasionMerge, OccasionUpdate
from .errors import (
    InUseError,
    ReferenceLoopError,
    TakenError,
    UnknownReferenceError,
    constraint_name,
)


def read_occasions(session: Session) -> list[Occasion]:
    """Occasions in list order: by position, then by name in Polish order.

    Every occasion starts at position 0, so the name decides until an admin sets
    the order, e.g. by the calendar.
    """

    statement = select(Occasion).order_by(
        col(Occasion.position), collate(col(Occasion.name), POLISH_COLLATION)
    )

    return list(session.exec(statement).all())


def read_occasion(session: Session, occasion_id: int) -> Occasion | None:
    """The occasion with this id, or None."""

    return session.get(Occasion, occasion_id)


def create_occasion(session: Session, data: OccasionCreate) -> Occasion:
    """Save a new occasion, its slug made from the name.

    ConflictError when another occasion differs only by letter case, spaces,
    dashes or Polish letters.
    """

    occasion = Occasion.model_validate({**data.model_dump(), "slug": data.name})
    session.add(occasion)
    _commit(session, occasion)
    session.refresh(occasion)

    return occasion


def update_occasion(
    session: Session, occasion_id: int, data: OccasionUpdate
) -> Occasion | None:
    """Change the fields sent; None when there is no such occasion.

    Recipes point at the occasion by id, so the change shows in all of them.
    """

    occasion = session.get(Occasion, occasion_id)
    if occasion is None:
        return None

    occasion.sqlmodel_update(data.model_dump(exclude_unset=True))
    session.add(occasion)
    _commit(session, occasion)
    session.refresh(occasion)

    return occasion


def delete_occasion(session: Session, occasion_id: int) -> bool:
    """Delete the occasion; False when there is none.

    ConflictError when a recipe has it: merge it into another instead.
    """

    occasion = session.get(Occasion, occasion_id)
    if occasion is None:
        return False

    session.delete(occasion)
    _commit(session, occasion)

    return True


def merge_occasion(
    session: Session, occasion_id: int, data: OccasionMerge
) -> Occasion | None:
    """Move this occasion's recipes to data.into_id, delete it, return the one left.

    None when there is no such occasion, UnknownReferenceError when the target
    does not exist, ReferenceLoopError when they are the same. A recipe that has
    both keeps one link. One commit: either everything moves or nothing does.
    """

    occasion = session.get(Occasion, occasion_id)
    if occasion is None:
        return None
    if data.into_id == occasion_id:
        raise ReferenceLoopError("An occasion cannot be merged into itself.")
    target = session.get(Occasion, data.into_id)
    if target is None:
        raise UnknownReferenceError(f"Occasion with id {data.into_id} not found.")

    has_target = select(RecipeOccasion.recipe_id).where(
        RecipeOccasion.occasion_id == data.into_id
    )
    already_there = set(session.exec(has_target).all())
    links = session.exec(
        select(RecipeOccasion).where(RecipeOccasion.occasion_id == occasion_id)
    ).all()
    for link in links:
        if link.recipe_id not in already_there:
            session.add(
                RecipeOccasion(recipe_id=link.recipe_id, occasion_id=data.into_id)
            )
        session.delete(link)
    # one flush deletes the links before the occasion: the unit of work orders
    # rows by their foreign keys, so RESTRICT sees no link left
    session.delete(occasion)
    _commit(session, occasion)
    session.refresh(target)

    return target


def _commit(session: Session, occasion: Occasion) -> None:
    """Commit, turning the database's refusals into ConflictError.

    The name and the slug are read before the rollback, which expires the object.
    """

    name, slug = occasion.name, occasion.slug
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        match constraint_name(error):
            case "uq_occasions_name_squeezed":
                raise TakenError(f"Occasion {name} already exists.") from error
            case "uq_occasions_slug_squeezed" | "occasions_slug_key":
                raise TakenError(
                    f"Another occasion has the address /okazje/{slug} "
                    "or one differing only by dashes."
                ) from error
            case "recipe_occasions_occasion_id_fkey":
                raise InUseError(
                    f"Occasion {name} is used in a recipe; merge it into another."
                ) from error
            case _:
                raise
