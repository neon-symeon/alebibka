"""import christmas eve 2023 recipes

Revision ID: 5edede41767f
Revises: 2518c688c60a
Create Date: 2026-12-17 21:10:00

Data: alembic/data/christmas_eve_2023.json, converted from the ChristmasEve_2023
project (receipts.py, source.py, enumerations.py): 25 recipes for Wigilia and the
ingredients they use. The recipes belong to the first admin, who must have signed in
with Google before this runs.
"""

import datetime as dt
import json
from collections.abc import Sequence
from pathlib import Path

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5edede41767f"
down_revision: str | Sequence[str] | None = "2518c688c60a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DATA = Path(__file__).parent.parent / "data" / "christmas_eve_2023.json"

# Table shapes as they are at this revision; the app models may change later.
users = sa.table("users", sa.column("id"), sa.column("is_admin"))
occasions = sa.table("occasions", sa.column("id"), sa.column("slug"))
shop_sections = sa.table("shop_sections", sa.column("id"), sa.column("name"))
ingredients = sa.table(
    "ingredients", sa.column("id"), sa.column("name"), sa.column("section_id")
)
recipes = sa.table(
    "recipes",
    *(
        sa.column(name)
        for name in [
            "id",
            "user_id",
            "title",
            "slug",
            "instructions",
            "servings",
            "author",
            "source_title",
            "source_year",
            "source_url",
            "source_page",
            "created_at",
            "updated_at",
        ]
    ),
)
recipe_ingredients = sa.table(
    "recipe_ingredients",
    *(
        sa.column(name)
        for name in [
            "recipe_id",
            "ingredient_id",
            "sub_recipe_id",
            "quantity",
            "unit",
            "position",
        ]
    ),
)
recipe_occasions = sa.table(
    "recipe_occasions", sa.column("recipe_id"), sa.column("occasion_id")
)


def load() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def id_of(ids: dict[str, int], name: str | None) -> int | None:
    """The id for a name; no name (null) means "none", an unknown name is an error."""
    return ids[name] if name else None


def unknown_names(
    data: dict, section_names: set[str], ingredient_names: set[str]
) -> list[str]:
    """Every name in the data that points at nothing, so one run reports all typos."""
    ingredient_names = ingredient_names | {item["name"] for item in data["ingredients"]}
    recipe_slugs = {recipe["slug"] for recipe in data["recipes"]}
    problems = [
        f"ingredient {item['name']!r}: unknown shop section {item['section']!r}"
        for item in data["ingredients"]
        if item["section"] and item["section"] not in section_names
    ]
    for recipe in data["recipes"]:
        for line in recipe["lines"]:
            ingredient, sub_recipe = line.get("ingredient"), line.get("sub_recipe")
            if ingredient and ingredient not in ingredient_names:
                problems.append(
                    f"recipe {recipe['slug']!r}: unknown ingredient {ingredient!r}"
                )
            if sub_recipe and sub_recipe not in recipe_slugs:
                problems.append(
                    f"recipe {recipe['slug']!r}: unknown sub-recipe {sub_recipe!r}"
                )
    return problems


def upgrade() -> None:
    bind = op.get_bind()
    data = load()

    owner_id = bind.scalar(
        sa.select(users.c.id).where(users.c.is_admin.is_(True)).order_by(users.c.id)
    )
    if owner_id is None:
        raise RuntimeError(
            "No admin user: sign in with Google as an ADMIN_EMAILS account first, "
            "then run alembic upgrade head again."
        )
    wigilia_id = bind.scalar(
        sa.select(occasions.c.id).where(occasions.c.slug == "wigilia")
    )
    section_ids = {
        name: id_
        for name, id_ in bind.execute(
            sa.select(shop_sections.c.name, shop_sections.c.id)
        )
    }

    ingredient_ids = {
        name: id_
        for name, id_ in bind.execute(sa.select(ingredients.c.name, ingredients.c.id))
    }

    # check every name before the first insert
    problems = unknown_names(data, set(section_ids), set(ingredient_ids))
    if wigilia_id is None:
        problems.append("occasion 'wigilia' is missing")
    if problems:
        raise RuntimeError(
            f"{DATA.name} does not match the database:\n" + "\n".join(problems)
        )

    # ingredients: reuse an existing one with the same name, add the rest
    for item in data["ingredients"]:
        if item["name"] not in ingredient_ids:
            ingredient_ids[item["name"]] = bind.scalar(
                sa.insert(ingredients)
                .values(
                    name=item["name"], section_id=id_of(section_ids, item["section"])
                )
                .returning(ingredients.c.id)
            )

    # recipes first, so sub-recipe lines can point at any of them
    now = dt.datetime.now(dt.UTC)
    recipe_ids = {}
    for recipe in data["recipes"]:
        fields = {k: v for k, v in recipe.items() if k != "lines"}
        recipe_ids[recipe["slug"]] = bind.scalar(
            sa.insert(recipes)
            .values(**fields, user_id=owner_id, created_at=now, updated_at=now)
            .returning(recipes.c.id)
        )

    for recipe in data["recipes"]:
        recipe_id = recipe_ids[recipe["slug"]]
        bind.execute(
            sa.insert(recipe_ingredients),
            [
                {
                    "recipe_id": recipe_id,
                    "ingredient_id": id_of(ingredient_ids, line.get("ingredient")),
                    "sub_recipe_id": id_of(recipe_ids, line.get("sub_recipe")),
                    "quantity": line["quantity"],
                    "unit": line["unit"],
                    "position": line["position"],
                }
                for line in recipe["lines"]
            ],
        )
        bind.execute(
            sa.insert(recipe_occasions).values(
                recipe_id=recipe_id, occasion_id=wigilia_id
            )
        )


def downgrade() -> None:
    """Remove the imported recipes and the ingredients no other recipe uses."""
    bind = op.get_bind()
    data = load()
    slugs = [recipe["slug"] for recipe in data["recipes"]]
    recipe_ids = sa.select(recipes.c.id).where(recipes.c.slug.in_(slugs))

    # lines first: a recipe used as a sub-recipe cannot go while a line points at it
    bind.execute(
        sa.delete(recipe_ingredients).where(
            recipe_ingredients.c.recipe_id.in_(recipe_ids)
        )
    )
    bind.execute(sa.delete(recipes).where(recipes.c.slug.in_(slugs)))

    names = [item["name"] for item in data["ingredients"]]
    still_used = sa.select(recipe_ingredients.c.ingredient_id).where(
        recipe_ingredients.c.ingredient_id.is_not(None)
    )
    bind.execute(
        sa.delete(ingredients).where(
            ingredients.c.name.in_(names), ingredients.c.id.not_in(still_used)
        )
    )
