"""record the author of ingredients and tags

Ingredients and tags get user_id, like recipes: only the author or an admin may change
or delete them. Rows already saved (the Christmas Eve import) go to the first admin,
the owner of the imported recipes; with rows and no admin the migration stops before
changing anything.

A tag used in a recipe can no longer be deleted: recipe_tags.tag_id changes from
CASCADE to RESTRICT, as for ingredients and occasions, so deleting a tag cannot take it
out of someone else's recipe.

Revision ID: b15423d1c95a
Revises: 4a76e4b09c80
Create Date: 2026-12-18 17:30:49.377665

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b15423d1c95a"
down_revision: str | Sequence[str] | None = "4a76e4b09c80"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = ("ingredients", "tags")

users = sa.table("users", sa.column("id"), sa.column("is_admin"))


def upgrade() -> None:
    bind = op.get_bind()
    owner_id = bind.scalar(
        sa.select(users.c.id).where(users.c.is_admin.is_(True)).order_by(users.c.id)
    )
    has_rows = any(
        bind.scalar(sa.select(sa.func.count()).select_from(sa.table(table)))
        for table in TABLES
    )
    if has_rows and owner_id is None:
        raise RuntimeError(
            "Ingredients or tags exist but no admin does: sign in with Google as an "
            "ADMIN_EMAILS account first, then run alembic upgrade head again."
        )

    for table in TABLES:
        # nullable first, filled, then NOT NULL: existing rows have no author yet
        op.add_column(table, sa.Column("user_id", sa.Integer(), nullable=True))
        op.execute(
            sa.table(table, sa.column("user_id")).update().values(user_id=owner_id)
        )
        op.alter_column(table, "user_id", nullable=False)
        op.create_index(op.f(f"ix_{table}_user_id"), table, ["user_id"], unique=False)
        op.create_foreign_key(
            f"{table}_user_id_fkey", table, "users", ["user_id"], ["id"]
        )

    op.drop_constraint("recipe_tags_tag_id_fkey", "recipe_tags", type_="foreignkey")
    op.create_foreign_key(
        "recipe_tags_tag_id_fkey",
        "recipe_tags",
        "tags",
        ["tag_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint("recipe_tags_tag_id_fkey", "recipe_tags", type_="foreignkey")
    op.create_foreign_key(
        "recipe_tags_tag_id_fkey",
        "recipe_tags",
        "tags",
        ["tag_id"],
        ["id"],
        ondelete="CASCADE",
    )

    for table in TABLES:
        op.drop_constraint(f"{table}_user_id_fkey", table, type_="foreignkey")
        op.drop_index(op.f(f"ix_{table}_user_id"), table_name=table)
        op.drop_column(table, "user_id")
