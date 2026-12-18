from sqlalchemy import collate
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from ..db import POLISH_COLLATION
from ..models import Tag, User
from ..models.tag import lowered
from ..schemas import TagCreate, TagUpdate
from .errors import (
    InUseError,
    NameTakenError,
    TakenError,
    constraint_name,
)
from .permissions import ensure_author_or_admin


def read_tags(session: Session) -> list[Tag]:
    """Every tag sorted by name in Polish order."""

    statement = select(Tag).order_by(collate(col(Tag.name), POLISH_COLLATION))

    return list(session.exec(statement).all())


def read_tag(session: Session, tag_id: int) -> Tag | None:
    """The tag with this id, or None."""

    return session.get(Tag, tag_id)


def create_tag(session: Session, data: TagCreate, user: User) -> Tag:
    """Save a new tag written by this user.

    NameTakenError with the saved tag when the name is taken in any letter case:
    "bezglutenu" next to "bezGlutenu".
    """

    tag = Tag.model_validate(data, update={"user_id": user.id})
    session.add(tag)
    _commit(session, tag)
    session.refresh(tag)

    return tag


def update_tag(
    session: Session, tag_id: int, data: TagUpdate, user: User
) -> Tag | None:
    """Rename the tag; None when there is no such tag.

    ForbiddenError when the user is neither its author nor an admin, NameTakenError
    when another tag has the name in any letter case.
    """

    tag = session.get(Tag, tag_id)
    if tag is None:
        return None
    ensure_author_or_admin(user, tag.user_id)

    tag.sqlmodel_update(data.model_dump(exclude_unset=True))
    session.add(tag)
    _commit(session, tag)
    session.refresh(tag)

    return tag


def delete_tag(session: Session, tag_id: int, user: User) -> bool:
    """Delete the tag; False when there is none.

    ForbiddenError when the user is neither its author nor an admin, ConflictError
    when a recipe has it, for its author too.
    """

    tag = session.get(Tag, tag_id)
    if tag is None:
        return False
    ensure_author_or_admin(user, tag.user_id)

    session.delete(tag)
    _commit(session, tag)

    return True


def find_tag_by_name(session: Session, name: str) -> Tag | None:
    """The tag whose name matches in any letter case, by the unique index's rule."""

    statement = select(Tag).where(lowered(col(Tag.name)) == lowered(name))

    return session.exec(statement).first()


def _commit(session: Session, tag: Tag) -> None:
    """Commit, turning the database's refusals into the service's errors.

    The name is read before the rollback, which expires the object. Only after a
    refusal does the service look for the tag that has the name: no query before
    the write can drift from the index.
    """

    name = tag.name
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        match constraint_name(error):
            case "uq_tags_name_lower":
                existing = find_tag_by_name(session, name)
                if existing is None:  # deleted between the refusal and the query
                    raise TakenError(f"Tag {name} already exists.") from error
                raise NameTakenError(
                    f"Tag {existing.name} already exists.", existing
                ) from error
            case "recipe_tags_tag_id_fkey":
                raise InUseError(
                    f"Tag {name} is used in a recipe; remove it there first."
                ) from error
            case _:
                raise
