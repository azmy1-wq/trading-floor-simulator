"""Add the progress of the interactive guide.

One row per account that has met the guide. Existing accounts get none, so
nothing interrupts them: they can start the guide from the Help page.

Revision ID: 0014
Revises: 0013
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "guide_progress",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("mission", sa.String(length=20), nullable=True),
        sa.Column("step", sa.String(length=30), nullable=True),
        sa.Column("language", sa.String(length=2), server_default="fr", nullable=False),
        sa.Column("trader", sa.String(length=10), server_default="fox", nullable=False),
        sa.Column(
            "medals",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('active', 'waiting', 'closed')", name=op.f("ck_guide_progress_status")
        ),
        sa.CheckConstraint("language IN ('fr', 'en')", name=op.f("ck_guide_progress_language")),
        sa.CheckConstraint(
            "trader IN ('fox', 'owl', 'panda')", name=op.f("ck_guide_progress_trader")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_guide_progress_user_id_users")
        ),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_guide_progress")),
    )


def downgrade() -> None:
    op.drop_table("guide_progress")
