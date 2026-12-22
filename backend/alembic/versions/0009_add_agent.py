"""Add the trading agent, its decisions, trial predictions and recommendations.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "trial_predictions",
        sa.Column("model_version_id", sa.BigInteger(), nullable=False),
        sa.Column("asset_id", sa.BigInteger(), nullable=False),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("probability", sa.Float(), nullable=False),
        sa.Column("usual", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(
            ["asset_id"], ["assets.id"], name=op.f("fk_trial_predictions_asset_id_assets")
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name=op.f("fk_trial_predictions_model_version_id_model_versions"),
        ),
        sa.PrimaryKeyConstraint(
            "model_version_id", "asset_id", "as_of", name=op.f("pk_trial_predictions")
        ),
    )
    op.create_table(
        "agents",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("portfolio_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("settings", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("last_day", sa.Date(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("status IN ('running', 'stopped')", name=op.f("ck_agents_status")),
        sa.ForeignKeyConstraint(
            ["portfolio_id"], ["portfolios.id"], name=op.f("fk_agents_portfolio_id_portfolios")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agents")),
        sa.UniqueConstraint("portfolio_id", name=op.f("uq_agents_portfolio_id")),
    )
    op.create_table(
        "recommendations",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("portfolio_id", sa.BigInteger(), nullable=False),
        sa.Column("model_version_id", sa.BigInteger(), nullable=True),
        sa.Column("profile", sa.String(length=10), nullable=False),
        sa.Column("market_day", sa.Date(), nullable=False),
        sa.Column("total_value", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("lines", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("measures", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("results", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "profile IN ('cautious', 'balanced', 'bold')", name=op.f("ck_recommendations_profile")
        ),
        sa.CheckConstraint(
            "status IN ('proposed', 'accepted', 'dismissed')",
            name=op.f("ck_recommendations_status"),
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name=op.f("fk_recommendations_model_version_id_model_versions"),
        ),
        sa.ForeignKeyConstraint(
            ["portfolio_id"],
            ["portfolios.id"],
            name=op.f("fk_recommendations_portfolio_id_portfolios"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recommendations")),
    )
    op.create_index(
        op.f("ix_recommendations_portfolio_id"), "recommendations", ["portfolio_id"], unique=False
    )
    op.create_table(
        "agent_decisions",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("agent_id", sa.BigInteger(), nullable=False),
        sa.Column("asset_id", sa.BigInteger(), nullable=False),
        sa.Column("prediction_id", sa.BigInteger(), nullable=True),
        sa.Column("order_id", sa.BigInteger(), nullable=True),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("action", sa.String(length=4), nullable=False),
        sa.Column("regime", sa.String(length=10), nullable=False),
        sa.Column("strategy", sa.String(length=10), nullable=False),
        sa.Column("probability", sa.Float(), nullable=False),
        sa.Column("usual", sa.Float(), nullable=False),
        sa.Column("checks", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("user_rating", sa.SmallInteger(), nullable=True),
        sa.CheckConstraint(
            "action IN ('buy', 'sell', 'hold')", name=op.f("ck_agent_decisions_action")
        ),
        sa.CheckConstraint(
            "user_rating BETWEEN 1 AND 5", name=op.f("ck_agent_decisions_user_rating")
        ),
        sa.ForeignKeyConstraint(
            ["agent_id"], ["agents.id"], name=op.f("fk_agent_decisions_agent_id_agents")
        ),
        sa.ForeignKeyConstraint(
            ["asset_id"], ["assets.id"], name=op.f("fk_agent_decisions_asset_id_assets")
        ),
        sa.ForeignKeyConstraint(
            ["order_id"], ["orders.id"], name=op.f("fk_agent_decisions_order_id_orders")
        ),
        sa.ForeignKeyConstraint(
            ["prediction_id"],
            ["predictions.id"],
            name=op.f("fk_agent_decisions_prediction_id_predictions"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_decisions")),
        sa.UniqueConstraint("order_id", name=op.f("uq_agent_decisions_order_id")),
    )
    op.create_index(
        "ix_agent_decisions_agent_id_day", "agent_decisions", ["agent_id", "day"], unique=False
    )

    op.execute("""
        INSERT INTO permissions (code, description) VALUES
        ('agent.use', 'Run a trading agent and judge its decisions')
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r, permissions p
        WHERE r.name IN ('administrator', 'user') AND p.code = 'agent.use'
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM role_permissions USING permissions
        WHERE permission_id = permissions.id AND code = 'agent.use'
    """)
    op.execute("DELETE FROM permissions WHERE code = 'agent.use'")
    op.drop_index("ix_agent_decisions_agent_id_day", table_name="agent_decisions")
    op.drop_table("agent_decisions")
    op.drop_index(op.f("ix_recommendations_portfolio_id"), table_name="recommendations")
    op.drop_table("recommendations")
    op.drop_table("agents")
    op.drop_table("trial_predictions")
