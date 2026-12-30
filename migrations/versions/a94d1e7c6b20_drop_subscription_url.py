"""Drop the old service links.

A downgrade adds the column back empty. The links themselves do not come back.
"""

import sqlalchemy as sa
from alembic import op

revision = "a94d1e7c6b20"
down_revision = "f2a6c81d5b37"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("subscriptions", "url")


def downgrade() -> None:
    op.add_column("subscriptions", sa.Column("url", sa.Text(), nullable=True))
