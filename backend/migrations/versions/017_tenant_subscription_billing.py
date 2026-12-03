"""tenant subscription billing fields

Revision ID: 017_subscription
Revises: 016_dgis_locations
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "017_subscription"
down_revision = "016_dgis_locations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "tenant",
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "tenant",
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "tenant",
        sa.Column("grace_ends_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "tenant",
        sa.Column("autopay_enabled", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column(
        "tenant",
        sa.Column("yookassa_payment_method_id", sa.String(64), nullable=True),
    )
    op.add_column("tenant", sa.Column("card_last4", sa.String(4), nullable=True))
    op.add_column(
        "platform_invoice",
        sa.Column("payment_kind", sa.String(32), server_default="manual", nullable=False),
    )
    op.add_column("platform_invoice", sa.Column("yookassa_payment_id", sa.String(64), nullable=True))
    op.add_column("platform_invoice", sa.Column("receipt_url", sa.Text(), nullable=True))

    op.alter_column("tenant", "subscription_status", server_default="pending_payment")


def downgrade() -> None:
    op.alter_column("tenant", "subscription_status", server_default="trial")
    op.drop_column("platform_invoice", "receipt_url")
    op.drop_column("platform_invoice", "yookassa_payment_id")
    op.drop_column("platform_invoice", "payment_kind")
    op.drop_column("tenant", "card_last4")
    op.drop_column("tenant", "yookassa_payment_method_id")
    op.drop_column("tenant", "autopay_enabled")
    op.drop_column("tenant", "grace_ends_at")
    op.drop_column("tenant", "current_period_end")
    op.drop_column("tenant", "current_period_start")