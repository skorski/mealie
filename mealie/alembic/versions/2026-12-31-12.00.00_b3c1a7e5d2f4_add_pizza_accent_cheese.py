"""add pizza accent cheese

Revision ID: b3c1a7e5d2f4
Revises: 7fde13b0aaf9
Create Date: 2026-12-31 12:00:00.000000

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "b3c1a7e5d2f4"
down_revision: str | None = "7fde13b0aaf9"
branch_labels: str | tuple[str, ...] | None = None
depends_on: str | tuple[str, ...] | None = None

# Frozen copy of components.json "accent_placement" at this revision. The new seed components (ricotta,
# buffalo sauce) and the accent pairs reach existing groups through the startup top-up.
PLACEMENT = {
    "fresh_mozz": "dollops",
    "lm_mozz": "mixed",
    "brick": "mixed",
    "provolone": "mixed",
    "fontina": "mixed",
    "goat_cheese": "dollops",
    "gorgonzola": "under",
    "smoked_gouda": "mixed",
    "pecorino": "after",
    "feta": "under",
    "cheddar": "mixed",
    "smoked_mozz": "mixed",
    "stracciatella": "after",
    "hard_cheese": "after",
}


def upgrade():
    with op.batch_alter_table("pizza_components", schema=None) as batch_op:
        batch_op.add_column(sa.Column("accent_placement", sa.String(), nullable=True))
    with op.batch_alter_table("pizza_build_parts", schema=None) as batch_op:
        batch_op.add_column(sa.Column("role", sa.String(), nullable=True))
        batch_op.add_column(sa.Column("placement", sa.String(), nullable=True))

    conn = op.get_bind()
    for key, placement in PLACEMENT.items():
        conn.execute(
            sa.text(
                "UPDATE pizza_components SET accent_placement = :placement"
                " WHERE key = :key AND slot = 'cheese' AND accent_placement IS NULL"
            ),
            {"placement": placement, "key": key},
        )


def downgrade():
    with op.batch_alter_table("pizza_build_parts", schema=None) as batch_op:
        batch_op.drop_column("placement")
        batch_op.drop_column("role")
    with op.batch_alter_table("pizza_components", schema=None) as batch_op:
        batch_op.drop_column("accent_placement")
