from decimal import Decimal

from sqlalchemy import collate
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from ..db import POLISH_COLLATION
from ..models import Ingredient, Occasion, Recipe, RecipeIngredient, Tag, User
from ..models.ingredient import squeezed
from ..schemas import RecipeCreate, RecipeLineIn, RecipeUpdate
from .errors import (
    ConflictError,
    InUseError,
    ReferenceLoopError,
    TakenError,
    UnknownReferenceError,
    constraint_name,
)
from .media import remove_photo_file
from .permissions import ensure_author_or_admin
from .tag import find_tag_by_name


def read_recipes(
    session: Session,
    occasion: str | None = None,
    tag: str | None = None,
    ingredient: str | None = None,
) -> list[Recipe]:
    """Recipes sorted by title in Polish order; each filter given narrows the list.

    The tag name must match exactly, as tags are stored in camelCase; the ingredient
    name ignores letter case and whitespace but must be whole: "buraki" does not find
    "buraki ćwikłowe", as the front picks names from GET /ingredients. Only the
    recipe's own lines count, not its sub-recipes.
    """

    statement = select(Recipe)

    if occasion:
        statement = statement.where(
            col(Recipe.occasions).any(col(Occasion.slug) == occasion)
        )

    if tag:
        statement = statement.where(col(Recipe.tags).any(col(Tag.name) == tag))

    if ingredient:
        statement = statement.where(
            col(Recipe.ingredient_links).any(
                col(RecipeIngredient.ingredient).has(
                    squeezed(col(Ingredient.name)) == squeezed(ingredient)
                )
            )
        )

    statement = statement.order_by(collate(col(Recipe.title), POLISH_COLLATION))

    return list(session.exec(statement).all())


def read_recipe(session: Session, slug: str) -> Recipe | None:
    """The recipe with this slug, or None."""

    statement = select(Recipe).where(col(Recipe.slug) == slug)

    return session.exec(statement).first()


# --- writing ---

# Metric units turned into the base unit when saved, so the database holds only g and
# ml (ADR 0003); the key is the unit lowercased. Natural units ("szklanka",
# "łyżeczka", "cup") stay as written.
BASE_UNITS: dict[str, tuple[Decimal, str]] = {
    "g": (Decimal(1), "g"),
    "dag": (Decimal(10), "g"),
    "dkg": (Decimal(10), "g"),
    "kg": (Decimal(1000), "g"),
    "ml": (Decimal(1), "ml"),
    "dl": (Decimal(100), "ml"),
    "l": (Decimal(1000), "ml"),
}


def to_base_unit(
    quantity: float | None, unit: str | None
) -> tuple[float | None, str | None]:
    """1.5 kg -> 1500 g, 0.4 l -> 400 ml; any other unit stays as it is.

    Through Decimal: in float 2.3 * 100 gives 229.99999999999997.
    """

    if unit is None or unit.lower() not in BASE_UNITS:
        return quantity, unit
    factor, base = BASE_UNITS[unit.lower()]
    if quantity is None:
        return None, base

    return float(Decimal(str(quantity)) * factor), base


def create_recipe(session: Session, data: RecipeCreate, user: User) -> Recipe:
    """Save a new recipe written by this user, with its lines, tags and occasions.

    An empty author becomes the user's name. UnknownReferenceError for an unknown
    ingredient, sub-recipe or occasion; ConflictError when the slug is taken. A new
    recipe cannot be in a loop: no recipe uses it yet.
    """

    fields = data.model_dump(exclude=_LISTS, exclude_none=True)
    recipe = Recipe.model_validate(
        fields, update={"user_id": user.id, "author": data.author or user.name}
    )
    recipe.ingredient_links = _lines(session, data.ingredients)
    recipe.tags = _tags(session, data.tags, user)
    recipe.occasions = _occasions(session, data.occasions)

    session.add(recipe)
    _commit(session, recipe)
    session.refresh(recipe)

    return recipe


def update_recipe(
    session: Session, slug: str, data: RecipeUpdate, user: User
) -> Recipe | None:
    """Change the fields sent; a list sent replaces the whole list. None: no recipe.

    ForbiddenError when the user is neither its author nor an admin,
    ReferenceLoopError when a sub-recipe uses this recipe, directly or deeper down.
    A null author becomes the name of the recipe's owner.
    """

    recipe = read_recipe(session, slug)
    if recipe is None:
        return None
    ensure_author_or_admin(user, recipe.user_id)

    fields = data.model_dump(exclude_unset=True, exclude=_LISTS)
    if "author" in fields and fields["author"] is None:
        owner = session.get(User, recipe.user_id)
        fields["author"] = owner.name if owner else None
    recipe.sqlmodel_update(fields)

    # read everything before changing a list: a query flushes pending changes
    if data.ingredients is not None:
        lines = _lines(session, data.ingredients)
        _ensure_no_loop(session, recipe, lines)
        recipe.ingredient_links = lines
    if data.tags is not None:
        recipe.tags = _tags(session, data.tags, user)
    if data.occasions is not None:
        recipe.occasions = _occasions(session, data.occasions)

    session.add(recipe)
    _commit(session, recipe)
    session.refresh(recipe)

    return recipe


def delete_recipe(session: Session, slug: str, user: User) -> bool:
    """Delete the recipe with its lines; False when there is none.

    ForbiddenError when the user is neither its author nor an admin, ConflictError
    when another recipe uses it as a sub-recipe, for its author too.
    """

    recipe = read_recipe(session, slug)
    if recipe is None:
        return False
    ensure_author_or_admin(user, recipe.user_id)

    photo = recipe.image_url
    session.delete(recipe)
    _commit(session, recipe)
    remove_photo_file(photo)  # after the commit: a refused delete keeps the photo

    return True


_LISTS = {"ingredients", "tags", "occasions"}


def _lines(session: Session, lines: list[RecipeLineIn]) -> list[RecipeIngredient]:
    """The lines as rows, in the order sent; UnknownReferenceError for a bad target.

    One query for the products and one for the sub-recipes, not one per line.
    """

    ingredient_ids = {line.ingredient_id for line in lines if line.ingredient_id}
    found = session.exec(
        select(Ingredient.id).where(col(Ingredient.id).in_(ingredient_ids))
    ).all()
    _ensure_found("Ingredients with id", ingredient_ids - set(found))

    slugs = {line.sub_recipe for line in lines if line.sub_recipe}
    sub_recipes = session.exec(select(Recipe).where(col(Recipe.slug).in_(slugs))).all()
    by_slug = {sub.slug: sub for sub in sub_recipes}
    _ensure_found("Recipes with slug", slugs - by_slug.keys())

    rows = []
    for position, line in enumerate(lines):
        quantity, unit = to_base_unit(line.quantity, line.unit)
        sub = by_slug[line.sub_recipe] if line.sub_recipe else None
        rows.append(
            RecipeIngredient(
                ingredient_id=line.ingredient_id,
                sub_recipe_id=sub.id if sub else None,
                quantity=quantity,
                unit=unit,
                note=line.note,
                position=position,
            )
        )

    return rows


def _ensure_found(what: str, missing: set[int] | set[str]) -> None:
    """UnknownReferenceError naming every record not found: all mistakes at once."""

    if missing:
        listed = ", ".join(str(key) for key in sorted(missing))
        raise UnknownReferenceError(f"{what} {listed} not found.")


def _ensure_no_loop(
    session: Session, recipe: Recipe, lines: list[RecipeIngredient]
) -> None:
    """ReferenceLoopError when a sub-recipe uses this recipe at any depth.

    A recursive query walks down from the new sub-recipes through the saved lines;
    UNION, not UNION ALL, stops on a loop already in the data. The database itself
    refuses only a recipe used directly by itself (not_own_sub_recipe).
    """

    sub_ids = {line.sub_recipe_id for line in lines if line.sub_recipe_id}
    if not sub_ids:
        return
    if recipe.id in sub_ids:
        raise ReferenceLoopError(f"Recipe {recipe.title} cannot use itself.")

    link = RecipeIngredient
    below = (
        select(col(link.sub_recipe_id).label("id"))
        .where(col(link.recipe_id).in_(sub_ids), col(link.sub_recipe_id).is_not(None))
        .cte("below", recursive=True)
    )
    below = below.union(
        select(col(link.sub_recipe_id)).where(
            col(link.recipe_id) == below.c.id, col(link.sub_recipe_id).is_not(None)
        )
    )
    loops = session.exec(select(below.c.id).where(below.c.id == recipe.id)).first()
    if loops is not None:
        raise ReferenceLoopError(
            f"A sub-recipe of {recipe.title} already uses it; that would be a loop."
        )


def _tags(session: Session, names: list[str], user: User) -> list[Tag]:
    """The saved tag for each name in any letter case; a new name adds a tag.

    "bezglutenu" gets the saved "bezGlutenu". A new tag belongs to this user. Names
    that differ only by letter case give one tag.
    """

    tags: dict[str, Tag] = {}
    for name in names:
        key = name.lower()
        if key in tags:
            continue
        tag = find_tag_by_name(session, name)
        tags[key] = tag or Tag.model_validate({"name": name, "user_id": user.id})

    return list(tags.values())


def _occasions(session: Session, slugs: list[str]) -> list[Occasion]:
    """The occasions with these slugs; UnknownReferenceError for an unknown one."""

    wanted = set(slugs)
    occasions = session.exec(
        select(Occasion).where(col(Occasion.slug).in_(wanted))
    ).all()
    by_slug = {occasion.slug: occasion for occasion in occasions}
    _ensure_found("Occasions with slug", wanted - by_slug.keys())

    return [by_slug[slug] for slug in dict.fromkeys(slugs)]


def _commit(session: Session, recipe: Recipe) -> None:
    """Commit, turning the database's refusals into the service's errors.

    The title and slug are read before the rollback, which expires the object.
    """

    title, slug = recipe.title, recipe.slug
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        match constraint_name(error):
            case "ix_recipes_slug":
                raise TakenError(
                    f"Another recipe has the address /przepisy/{slug}/; send a slug."
                ) from error
            case "recipe_ingredients_sub_recipe_id_fkey":
                raise InUseError(
                    f"Recipe {title} is used in another recipe; remove it there first."
                ) from error
            case "uq_tags_name_lower":
                raise ConflictError(
                    "A tag of this recipe was added meanwhile; send it again."
                ) from error
            case "recipe_ingredients_ingredient_id_fkey":
                raise UnknownReferenceError(
                    "An ingredient of this recipe was deleted meanwhile."
                ) from error
            case "not_own_sub_recipe":
                raise ReferenceLoopError(
                    f"Recipe {title} cannot use itself."
                ) from error
            case _:
                raise
