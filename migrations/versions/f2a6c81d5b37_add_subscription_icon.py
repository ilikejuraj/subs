"""Store a copy of each service's icon and the color of its logo.

Both columns are nullable, because the previous version of the app does not fill them.
"""

import sqlalchemy as sa
from alembic import op

revision = "f2a6c81d5b37"
down_revision = "e83b9a025f14"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("subscriptions", sa.Column("icon", sa.Text(), nullable=True))
    op.add_column("subscriptions", sa.Column("icon_color", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("subscriptions", "icon_color")
    op.drop_column("subscriptions", "icon")
