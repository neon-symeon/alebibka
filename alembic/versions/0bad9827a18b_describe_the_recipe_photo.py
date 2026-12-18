"""describe the recipe photo

recipes.image_alt says what the photo shows, for screen readers and Google. Empty
for every recipe saved so far: the API shows the title in its place.

Revision ID: 0bad9827a18b
Revises: d3916209e9a4
Create Date: 2026-12-18 23:35:05.013951

"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel.sql.sqltypes

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0bad9827a18b"
down_revision: str | Sequence[str] | None = "d3916209e9a4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "recipes",
        sa.Column(
            "image_alt", sqlmodel.sql.sqltypes.AutoString(length=255), nullable=True
        ),
    )


def downgrade() -> None:
    op.drop_column("recipes", "image_alt")
