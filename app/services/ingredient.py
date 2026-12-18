from sqlalchemy import collate
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from ..db import POLISH_COLLATION
from ..models import Ingredient, User
from ..schemas import IngredientCreate, IngredientUpdate
from .errors import (
    InUseError,
    TakenError,
    UnknownReferenceError,
    constraint_name,
)
from .permissions import ensure_author_or_admin


def read_ingredients(session: Session) -> list[Ingredient]:
    """Every ingredient sorted by name in Polish order."""

    statement = select(Ingredient).order_by(
        collate(col(Ingredient.name), POLISH_COLLATION)
    )

    return list(session.exec(statement).all())


def read_ingredient(session: Session, ingredient_id: int) -> Ingredient | None:
    """The ingredient with this id, or None."""

    return session.get(Ingredient, ingredient_id)


def create_ingredient(
    session: Session, data: IngredientCreate, user: User
) -> Ingredient:
    """Save a new ingredient written by this user.

    ConflictError when the name is taken (letter case and spaces aside),
    UnknownReferenceError when the shop section does not exist.
    """

    ingredient = Ingredient.model_validate(data, update={"user_id": user.id})
    session.add(ingredient)
    _commit(session, ingredient)
    session.refresh(ingredient)

    return ingredient


def update_ingredient(
    session: Session, ingredient_id: int, data: IngredientUpdate, user: User
) -> Ingredient | None:
    """Change the fields sent; None when there is no such ingredient.

    ForbiddenError when the user is neither its author nor an admin; the author
    stays the same whoever changes it.
    """

    ingredient = session.get(Ingredient, ingredient_id)
    if ingredient is None:
        return None
    ensure_author_or_admin(user, ingredient.user_id)

    ingredient.sqlmodel_update(data.model_dump(exclude_unset=True))
    session.add(ingredient)
    _commit(session, ingredient)
    session.refresh(ingredient)

    return ingredient


def delete_ingredient(session: Session, ingredient_id: int, user: User) -> bool:
    """Delete the ingredient; False when there is none.

    ForbiddenError when the user is neither its author nor an admin, ConflictError
    when a recipe uses it, for its author too.
    """

    ingredient = session.get(Ingredient, ingredient_id)
    if ingredient is None:
        return False
    ensure_author_or_admin(user, ingredient.user_id)

    session.delete(ingredient)
    _commit(session, ingredient)

    return True


def _commit(session: Session, ingredient: Ingredient) -> None:
    """Commit, turning the database's refusals into the service's errors.

    The name and the section are read before the rollback: it expires the object,
    and reading an expired attribute of a deleted row fails.
    """

    name, section_id = ingredient.name, ingredient.section_id
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        match constraint_name(error):
            case "uq_ingredients_name_squeezed":
                raise TakenError(f"Ingredient {name} already exists.") from error
            case "recipe_ingredients_ingredient_id_fkey":
                raise InUseError(
                    f"Ingredient {name} is used in a recipe; remove it there first."
                ) from error
            case "ingredients_section_id_fkey":
                raise UnknownReferenceError(
                    f"Shop section with id {section_id} not found."
                ) from error
            case _:
                raise
