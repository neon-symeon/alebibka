"""compare names by the polish icu collation

Ingredient names become unique regardless of letter case and whitespace, with the same
expression the ?ingredient= filter uses (squeezed in app/models/ingredient.py); the
plain unique constraint on the name goes, as the new index covers it. The tag and
shop section indexes lower names by the ICU collation, as lower() under collation "C"
leaves "Ś" as it is.

If two ingredients already differ only in case or spaces, creating the index fails
and the migration stops before changing anything: merge them first.

Revision ID: 4a76e4b09c80
Revises: 5edede41767f
Create Date: 2026-12-18 13:59:50.214994

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4a76e4b09c80"
down_revision: str | Sequence[str] | None = "5edede41767f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# the same SQL as create_all renders from the models
INGREDIENT_NAME_SQUEEZED = (
    r"""lower(regexp_replace(name, '[\s\u00a0]', '', 'g') COLLATE "pl-PL-x-icu")"""
)
NAME_LOWER_ICU = 'lower(name COLLATE "pl-PL-x-icu")'
# index name -> table; both indexes are lower(name), only the collation changes
NAME_LOWER_INDEXES = {
    "uq_tags_name_lower": "tags",
    "uq_shop_sections_name_lower": "shop_sections",
}


def upgrade() -> None:
    op.create_index(
        "uq_ingredients_name_squeezed",
        "ingredients",
        [sa.text(INGREDIENT_NAME_SQUEEZED)],
        unique=True,
    )
    op.drop_constraint("ingredients_name_key", "ingredients", type_="unique")

    for index, table in NAME_LOWER_INDEXES.items():
        op.drop_index(index, table_name=table)
        op.create_index(index, table, [sa.text(NAME_LOWER_ICU)], unique=True)


def downgrade() -> None:
    for index, table in NAME_LOWER_INDEXES.items():
        op.drop_index(index, table_name=table)
        op.create_index(index, table, [sa.text("lower(name)")], unique=True)

    op.create_unique_constraint("ingredients_name_key", "ingredients", ["name"])
    op.drop_index("uq_ingredients_name_squeezed", table_name="ingredients")
