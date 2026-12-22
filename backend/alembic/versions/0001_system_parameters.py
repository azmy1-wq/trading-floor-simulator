"""Create system_parameters with its default values.

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

DEFAULTS = [
    ("trading.initial_cash", "100000.00", "Starting cash of a new portfolio, in USD"),
    ("trading.commission_rate", "0.0010", "Commission, as a share of the order value"),
    ("trading.half_spread_rate", "0.0005", "Half of the bid-ask spread, as a share of the price"),
    ("trading.slippage_rate", "0.0005", "Price movement during execution, as a share of the price"),
    ("risk.max_position_share", "0.25", "Largest share of a portfolio in one asset"),
    ("risk.max_class_share", "0.60", "Largest share of a portfolio in one asset class"),
    ("risk.max_daily_var_share", "0.05", "Largest one-day Value at Risk, as a share of the value"),
    ("stress.min_cet1_ratio", "0.045", "Minimum CET1 capital ratio (Basel III)"),
    ("stress.min_total_capital_ratio", "0.08", "Minimum total capital ratio (Basel III)"),
    ("stress.islamic_alpha", "0.30", "Share of investment-account assets counted in capital needs"),
]


def upgrade() -> None:
    table = op.create_table(
        "system_parameters",
        sa.Column("key", sa.String(80), nullable=False),
        sa.Column("value", postgresql.JSONB(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_system_parameters")),
    )
    op.bulk_insert(table, [{"key": k, "value": v, "description": d} for k, v, d in DEFAULTS])


def downgrade() -> None:
    op.drop_table("system_parameters")
