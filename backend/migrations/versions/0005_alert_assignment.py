from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005_alert_assignment"
down_revision = "0004_phase5_detections"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("alerts", sa.Column("assigned_to", sa.String(length=256), nullable=True))


def downgrade() -> None:
    op.drop_column("alerts", "assigned_to")
