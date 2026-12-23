"""Add onboarding, password recovery, the watchlist and the state of notifications.

Existing accounts keep everything: they are marked as already introduced, and
the level "professional" is renamed "advanced".

Revision ID: 0012
Revises: 0011
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

LEVELS = "ck_users_experience_level"


def upgrade() -> None:
    op.drop_constraint(op.f(LEVELS), "users", type_="check")
    op.execute(
        "UPDATE users SET experience_level = 'advanced' WHERE experience_level = 'professional'"
    )
    op.create_check_constraint(
        op.f(LEVELS), "users", "experience_level IN ('beginner', 'intermediate', 'advanced')"
    )
    op.add_column("users", sa.Column("onboarded_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "users",
        sa.Column(
            "interests",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column("users", sa.Column("starting_capital", sa.Numeric(18, 2), nullable=True))
    op.add_column(
        "users", sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column(
            "notifications_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.execute("UPDATE users SET onboarded_at = created_at")
    op.add_column(
        "refresh_tokens",
        sa.Column("is_persistent", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.create_table(
        "password_resets",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("token_hash", sa.LargeBinary(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_password_resets_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_password_resets")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_password_resets_token_hash")),
    )
    op.create_index(op.f("ix_password_resets_user_id"), "password_resets", ["user_id"])
    op.create_table(
        "watchlist_items",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("asset_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["asset_id"], ["assets.id"], name=op.f("fk_watchlist_items_asset_id_assets")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_watchlist_items_user_id_users")
        ),
        sa.PrimaryKeyConstraint("user_id", "asset_id", name=op.f("pk_watchlist_items")),
    )
    op.execute("""
        INSERT INTO system_parameters (key, value, description) VALUES
        ('trading.max_initial_cash', '"1000000.00"', 'Largest starting cash a user can choose for a portfolio')
    """)


def downgrade() -> None:
    op.execute("DELETE FROM system_parameters WHERE key = 'trading.max_initial_cash'")
    op.drop_table("watchlist_items")
    op.drop_table("password_resets")
    op.drop_column("refresh_tokens", "is_persistent")
    for column in (
        "notifications_seen_at",
        "terms_accepted_at",
        "starting_capital",
        "interests",
        "onboarded_at",
    ):
        op.drop_column("users", column)
    op.drop_constraint(op.f(LEVELS), "users", type_="check")
    op.execute(
        "UPDATE users SET experience_level = 'professional' WHERE experience_level <> 'beginner'"
    )
    op.create_check_constraint(
        op.f(LEVELS), "users", "experience_level IN ('beginner', 'professional')"
    )
