"""platform admin, dgis leads and scrape jobs

Revision ID: 018_platform_admin
Revises: 017_subscription
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "018_platform_admin"
down_revision = "017_subscription"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "user_account",
        sa.Column("is_admin", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "user_account",
        sa.Column("telegram_username", sa.String(64), nullable=True),
    )
    op.create_index("ix_user_account_telegram_username", "user_account", ["telegram_username"])

    op.create_table(
        "platform_admin_username",
        sa.Column("username", sa.String(64), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.execute(
        sa.text(
            "INSERT INTO platform_admin_username (username) VALUES ('zad1ra_b0b') ON CONFLICT DO NOTHING"
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE user_account
            SET is_admin = true
            WHERE lower(telegram_username) = 'zad1ra_b0b'
            """
        )
    )

    op.create_table(
        "dgis_scrape_job",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("user_account.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("city_slugs", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("queries", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("rubrics_filter", postgresql.JSONB(), nullable=True),
        sa.Column("max_pages_per_query", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("delay_ms", sa.Integer(), nullable=False, server_default="1200"),
        sa.Column("firms_seen", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("leads_saved", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("skipped_has_site", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("errors", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_dgis_scrape_job_status", "dgis_scrape_job", ["status"])

    op.create_table(
        "dgis_lead",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("firm_id", sa.String(32), nullable=False, unique=True),
        sa.Column("name", sa.String(512), nullable=False),
        sa.Column("phone", sa.String(64), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("dgis_url", sa.String(512), nullable=False),
        sa.Column("city_slug", sa.String(64), nullable=False),
        sa.Column("rubrics", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("rating", sa.Float(), nullable=True),
        sa.Column("reviews_count", sa.Integer(), nullable=True),
        sa.Column("has_own_website", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("website_url", sa.String(512), nullable=True),
        sa.Column("website_reason", sa.String(32), nullable=True),
        sa.Column("pipeline_status", sa.String(32), nullable=False, server_default="new"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "last_job_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("dgis_scrape_job.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "matched_tenant_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("tenant.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "parsed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_dgis_lead_city_status", "dgis_lead", ["city_slug", "pipeline_status"])
    op.create_index("ix_dgis_lead_has_site_status", "dgis_lead", ["has_own_website", "pipeline_status"])


def downgrade() -> None:
    op.drop_index("ix_dgis_lead_has_site_status", table_name="dgis_lead")
    op.drop_index("ix_dgis_lead_city_status", table_name="dgis_lead")
    op.drop_table("dgis_lead")
    op.drop_index("ix_dgis_scrape_job_status", table_name="dgis_scrape_job")
    op.drop_table("dgis_scrape_job")
    op.drop_table("platform_admin_username")
    op.drop_index("ix_user_account_telegram_username", table_name="user_account")
    op.drop_column("user_account", "telegram_username")
    op.drop_column("user_account", "is_admin")