"""order occasions and compare them like tags

Occasions get position, the order on the list (e.g. by the calendar), as shop
sections have; rows already saved get 0, so the name decides until an admin sets it.

Two occasions can no longer differ only by letter case, spaces, dashes or Polish
letters: the name is compared lowercase without whitespace (the same expression as
for ingredient names), the slug without its dashes, so "Boże Narodzenie"
(boze-narodzenie) and "bozenarodzenie" clash. The plain unique constraint on the
name goes, as the new indexes cover it; the one on the slug stays for page lookups.

If two occasions already clash, creating an index fails and the migration stops
before changing anything: merge them first.

Revision ID: d3916209e9a4
Revises: b15423d1c95a
Create Date: 2026-12-18 19:27:39.149994

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d3916209e9a4"
down_revision: str | Sequence[str] | None = "b15423d1c95a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# the same SQL as create_all renders from the models
NAME_SQUEEZED = (
    r"""lower(regexp_replace(name, '[\s\u00a0]', '', 'g') COLLATE "pl-PL-x-icu")"""
)
SLUG_SQUEEZED = "replace(slug, '-', '')"


def upgrade() -> None:
    op.create_index(
        "uq_occasions_name_squeezed", "occasions", [sa.text(NAME_SQUEEZED)], unique=True
    )
    op.create_index(
        "uq_occasions_slug_squeezed", "occasions", [sa.text(SLUG_SQUEEZED)], unique=True
    )
    op.drop_constraint("occasions_name_key", "occasions", type_="unique")

    # the default fills rows already saved, then goes: the model has none, as for
    # shop sections, so every insert states its position
    op.add_column(
        "occasions",
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
    )
    op.alter_column("occasions", "position", server_default=None)


def downgrade() -> None:
    op.drop_column("occasions", "position")

    op.create_unique_constraint("occasions_name_key", "occasions", ["name"])
    op.drop_index("uq_occasions_slug_squeezed", table_name="occasions")
    op.drop_index("uq_occasions_name_squeezed", table_name="occasions")
