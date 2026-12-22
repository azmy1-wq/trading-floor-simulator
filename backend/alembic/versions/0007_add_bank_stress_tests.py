"""Add banks, stress scenarios and stress tests.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

PARAMETERS = [
    ("stress.loss_given_default", "0.45", "Stress tests: share of a bad loan that is never repaid"),
    ("stress.payout", "0.50", "Stress tests: share of a profit paid to the shareholders"),
    (
        "stress.alpha",
        "0.30",
        "Stress tests: share of the investment accounts' losses taken by a non-conventional bank",
    ),
    (
        "stress.tier1_minimum",
        "0.07",
        "Stress tests: smallest Tier 1 capital ratio allowed (7% in Tunisia)",
    ),
    (
        "stress.capital_minimum",
        "0.10",
        "Stress tests: smallest total capital ratio allowed (10% in Tunisia)",
    ),
]
# Placeholders of the first migration, never used until now.
OLD_PARAMETERS = [
    ("stress.min_cet1_ratio", "0.045", "Minimum CET1 capital ratio (Basel III)"),
    ("stress.min_total_capital_ratio", "0.08", "Minimum total capital ratio (Basel III)"),
    ("stress.islamic_alpha", "0.30", "Share of investment-account assets counted in capital needs"),
]

# Tier 1 capital is 88% of the equity at BIAT, the only bank that publishes both here. The
# same share is used for the others, and their risk-weighted assets follow from their ratio.
SPLIT = "The split of the securities, their duration and the sensitivity to rates are estimates of this project."
BANKS = [
    (
        "BIAT",
        "conventional",
        False,
        "Individual accounts at 31 December 2025 (tunis-stockexchange.com) and annual report 2025 "
        "(cmf.tn) for the capital, the risk-weighted assets and the shares held. " + SPLIT,
        {
            "fiscal_year": 2025,
            "total_assets": 26607.0,
            "gross_financing": 14380.8,
            "npl_ratio": 0.0814,
            "provisions": 1091.1,
            "liquid_assets": 5364.6,
            "fixed_income": 5613.4,
            "equities": 1471.0,
            "duration": 3,
            "deposits": 22291.0,
            "equity": 2367.8,
            "tier1_capital": 2083.2,
            "total_capital": 3135.5,
            "risk_weighted_assets": 19839.9,
            "operating_income": 1594.8,
            "operating_costs": 711.1,
            "cost_of_risk": 210.5,
            "net_income": 385.3,
            "floating_share": 0.7,
            "deposit_sensitivity": 0.55,
        },
        {},
        ["duration", "floating_share", "deposit_sensitivity"],
    ),
    (
        "Amen Bank",
        "conventional",
        False,
        "Individual accounts at 31 December 2025 (tunis-stockexchange.com). Capital ratios published "
        "for 2025: 12.47% Tier 1 and 16.85% in total. " + SPLIT,
        {
            "fiscal_year": 2025,
            "total_assets": 12569.0,
            "gross_financing": 8397.8,
            "npl_ratio": 0.1156,
            "provisions": 646.1,
            "liquid_assets": 1038.4,
            "fixed_income": 2627.6,
            "equities": 656.9,
            "duration": 3,
            "deposits": 8720.4,
            "equity": 1707.4,
            "tier1_capital": 1502.5,
            "total_capital": 2030.2,
            "risk_weighted_assets": 12048.9,
            "operating_income": 590.1,
            "operating_costs": 242.7,
            "cost_of_risk": 78.0,
            "net_income": 248.7,
            "floating_share": 0.7,
            "deposit_sensitivity": 0.9,
        },
        {},
        [
            "fixed_income",
            "equities",
            "duration",
            "tier1_capital",
            "total_capital",
            "risk_weighted_assets",
            "floating_share",
            "deposit_sensitivity",
        ],
    ),
    (
        "Banque Zitouna",
        "non_conventional",
        False,
        "Accounts at 31 December 2024 and annual report 2024 (cmf.tn), the last year with published "
        "capital ratios: 10.85% Tier 1 and 12.12% in total. " + SPLIT,
        {
            "fiscal_year": 2024,
            "total_assets": 7432.7,
            "gross_financing": 6071.9,
            "npl_ratio": 0.0820,
            "provisions": 245.6,
            "liquid_assets": 956.1,
            "fixed_income": 263.3,
            "equities": 65.8,
            "duration": 2,
            "deposits": 6320.7,
            "equity": 682.8,
            "tier1_capital": 600.9,
            "total_capital": 671.2,
            "risk_weighted_assets": 5538.2,
            "operating_income": 400.2,
            "operating_costs": 228.2,
            "cost_of_risk": 74.8,
            "net_income": 74.2,
            "floating_share": 0.2,
            "deposit_sensitivity": 0,
            "investment_accounts": 4555.1,
            "distributed_profit": 269.1,
            "profit_reserve": 0,
            "risk_reserve": 0.1,
        },
        {"sale": 0.6452, "lease": 0.1185, "agency": 0.0801, "other": 0.1562},
        [
            "fixed_income",
            "equities",
            "duration",
            "tier1_capital",
            "total_capital",
            "risk_weighted_assets",
            "floating_share",
        ],
    ),
    (
        "Al Baraka Bank Tunisie",
        "non_conventional",
        False,
        "Accounts at 31 December 2025 (cmf.tn). Capital ratios of the end of 2024, from the rating "
        "agency IIRA: 19.6% Tier 1 and 20.8% in total. " + SPLIT,
        {
            "fiscal_year": 2025,
            "total_assets": 2657.4,
            "gross_financing": 1758.2,
            "npl_ratio": 0.0590,
            "provisions": 72.0,
            "liquid_assets": 382.4,
            "fixed_income": 333.0,
            "equities": 83.3,
            "duration": 2,
            "deposits": 1837.5,
            "equity": 318.6,
            "tier1_capital": 280.4,
            "total_capital": 297.6,
            "risk_weighted_assets": 1430.6,
            "operating_income": 155.9,
            "operating_costs": 82.5,
            "cost_of_risk": 15.7,
            "net_income": 42.0,
            "floating_share": 0.2,
            "deposit_sensitivity": 0,
            "investment_accounts": 1133.7,
            "distributed_profit": 50.7,
            "profit_reserve": 0,
            "risk_reserve": 0,
        },
        {"sale": 0.6899, "lease": 0.2077, "other": 0.1024},
        [
            "fixed_income",
            "equities",
            "duration",
            "tier1_capital",
            "total_capital",
            "risk_weighted_assets",
            "floating_share",
        ],
    ),
    (
        "Example bank, conventional",
        "conventional",
        True,
        "Invented. It has the same balance sheet as the other example bank: only the business model differs.",
        {
            "fiscal_year": 2025,
            "total_assets": 10000,
            "gross_financing": 7000,
            "npl_ratio": 0.08,
            "provisions": 450,
            "liquid_assets": 1200,
            "fixed_income": 1500,
            "equities": 200,
            "duration": 3,
            "deposits": 8000,
            "equity": 900,
            "tier1_capital": 800,
            "total_capital": 1000,
            "risk_weighted_assets": 7200,
            "operating_income": 500,
            "operating_costs": 260,
            "cost_of_risk": 80,
            "net_income": 100,
            "floating_share": 0.6,
            "deposit_sensitivity": 0.7,
        },
        {},
        [],
    ),
    (
        "Example bank, non-conventional",
        "non_conventional",
        True,
        "Invented. It has the same balance sheet as the other example bank: only the business model differs.",
        {
            "fiscal_year": 2025,
            "total_assets": 10000,
            "gross_financing": 7000,
            "npl_ratio": 0.08,
            "provisions": 450,
            "liquid_assets": 1200,
            "fixed_income": 1500,
            "equities": 200,
            "duration": 3,
            "deposits": 8000,
            "equity": 900,
            "tier1_capital": 800,
            "total_capital": 1000,
            "risk_weighted_assets": 7200,
            "operating_income": 500,
            "operating_costs": 260,
            "cost_of_risk": 80,
            "net_income": 100,
            "floating_share": 0.2,
            "deposit_sensitivity": 0,
            "investment_accounts": 5000,
            "distributed_profit": 250,
            "profit_reserve": 10,
            "risk_reserve": 10,
        },
        {"sale": 0.65, "lease": 0.2, "partnership": 0.1, "other": 0.05},
        [],
    ),
]
NONE = {"investment_accounts": 0, "distributed_profit": 0, "profit_reserve": 0, "risk_reserve": 0}

SCENARIOS = [
    (
        "Rise in interest rates",
        "Market rates jump by 3 points and stay high.",
        {"interest_rate": [3, 3, 3]},
    ),
    ("Market crash", "Share prices lose 40%, then a little more.", {"equity_market": [40, 10, 0]}),
    ("Rise in unemployment", "Unemployment climbs for two years.", {"unemployment": [2, 4, 4]}),
    ("Recession", "Growth stays far below its usual pace for two years.", {"gdp": [4, 3, 0]}),
    (
        "Wave of defaults",
        "Twice as many borrowers stop paying, then a slow return to normal.",
        {"default_rate": [100, 100, 50]},
    ),
    (
        "Fall in asset quality",
        "The guarantees behind the loans lose a quarter of their value.",
        {"asset_quality": [15, 25, 25]},
    ),
    ("Fall in income", "The bank earns a quarter less.", {"income": [25, 25, 15]}),
    (
        "Severe crisis",
        "The seven shocks together. The loss of growth (6.3% in three years) and the rise of unemployment "
        "(6.1 points) are close to those of the European Banking Authority's 2025 test. The rest is chosen by this project.",
        {
            "interest_rate": [2, 2, 1],
            "equity_market": [40, 10, 0],
            "unemployment": [2, 4.5, 6.1],
            "gdp": [3.5, 2.3, 0.5],
            "default_rate": [50, 50, 25],
            "asset_quality": [10, 15, 15],
            "income": [10, 10, 5],
        },
    ),
]


def replace_parameters(new: list[tuple[str, str, str]]) -> None:
    table = sa.Table("system_parameters", sa.MetaData(), autoload_with=op.get_bind())
    op.execute(table.delete().where(table.c.key.like("stress.%")))
    op.bulk_insert(
        table, [{"key": key, "value": value, "description": text} for key, value, text in new]
    )


def upgrade() -> None:
    op.create_table(
        "banks",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("country", sa.String(length=2), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("data_source", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "category IN ('conventional', 'non_conventional')", name=op.f("ck_banks_category")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_banks")),
        sa.UniqueConstraint("name", name=op.f("uq_banks_name")),
    )
    op.create_table(
        "bank_financials",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("bank_id", sa.BigInteger(), nullable=False),
        sa.Column("fiscal_year", sa.SmallInteger(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("total_assets", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("gross_financing", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("npl_ratio", sa.Numeric(precision=10, scale=5), nullable=False),
        sa.Column("provisions", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("liquid_assets", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("fixed_income", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("equities", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("duration", sa.Numeric(precision=10, scale=5), nullable=False),
        sa.Column("deposits", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("equity", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("tier1_capital", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("total_capital", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("risk_weighted_assets", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("operating_income", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("operating_costs", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("cost_of_risk", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("net_income", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("floating_share", sa.Numeric(precision=10, scale=5), nullable=False),
        sa.Column("deposit_sensitivity", sa.Numeric(precision=10, scale=5), nullable=False),
        sa.Column("investment_accounts", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("distributed_profit", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("profit_reserve", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("risk_reserve", sa.Numeric(precision=20, scale=2), nullable=False),
        sa.Column("financing_mix", postgresql.JSONB(), nullable=False),
        sa.Column("estimated", postgresql.JSONB(), nullable=False),
        sa.ForeignKeyConstraint(
            ["bank_id"], ["banks.id"], name=op.f("fk_bank_financials_bank_id_banks")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bank_financials")),
        sa.UniqueConstraint("bank_id", "fiscal_year", name=op.f("uq_bank_financials_bank_id")),
    )
    op.create_table(
        "stress_scenarios",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("origin", sa.String(length=15), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("shocks", postgresql.JSONB(), nullable=False),
        sa.CheckConstraint(
            "origin IN ('predefined', 'user', 'generated')", name=op.f("ck_stress_scenarios_origin")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_stress_scenarios_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stress_scenarios")),
    )
    op.create_index(
        op.f("ix_stress_scenarios_user_id"), "stress_scenarios", ["user_id"], unique=False
    )
    op.create_table(
        "stress_tests",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("model_version_id", sa.BigInteger(), nullable=False),
        sa.Column("assumptions", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["model_version_id"],
            ["model_versions.id"],
            name=op.f("fk_stress_tests_model_version_id_model_versions"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_stress_tests_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stress_tests")),
    )
    op.create_index(op.f("ix_stress_tests_user_id"), "stress_tests", ["user_id"], unique=False)
    op.create_table(
        "stress_runs",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("stress_test_id", sa.BigInteger(), nullable=False),
        sa.Column("bank_financial_id", sa.BigInteger(), nullable=False),
        sa.Column("scenario_name", sa.String(length=100), nullable=False),
        sa.Column("shocks", postgresql.JSONB(), nullable=False),
        sa.Column("resilience_level", sa.String(length=15), nullable=False),
        sa.Column("baseline", postgresql.JSONB(), nullable=False),
        sa.Column("stressed", postgresql.JSONB(), nullable=False),
        sa.Column("losses", postgresql.JSONB(), nullable=False),
        sa.Column("breaking_point", sa.Double(), nullable=True),
        sa.ForeignKeyConstraint(
            ["bank_financial_id"],
            ["bank_financials.id"],
            name=op.f("fk_stress_runs_bank_financial_id_bank_financials"),
        ),
        sa.ForeignKeyConstraint(
            ["stress_test_id"],
            ["stress_tests.id"],
            name=op.f("fk_stress_runs_stress_test_id_stress_tests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stress_runs")),
    )
    op.create_index(
        op.f("ix_stress_runs_stress_test_id"), "stress_runs", ["stress_test_id"], unique=False
    )
    op.add_column("explanations", sa.Column("stress_run_id", sa.BigInteger(), nullable=True))
    op.create_unique_constraint(
        op.f("uq_explanations_stress_run_id"), "explanations", ["stress_run_id"]
    )
    op.create_foreign_key(
        op.f("fk_explanations_stress_run_id_stress_runs"),
        "explanations",
        "stress_runs",
        ["stress_run_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.drop_constraint(op.f("ck_explanations_one_subject"), "explanations", type_="check")
    op.create_check_constraint(
        op.f("ck_explanations_one_subject"),
        "explanations",
        "num_nonnulls(prediction_id, model_version_id, stress_run_id) = 1",
    )

    connection = op.get_bind()
    tables = {
        name: sa.Table(name, sa.MetaData(), autoload_with=connection)
        for name in ("banks", "bank_financials", "stress_scenarios")
    }
    replace_parameters(PARAMETERS)
    for name, category, is_synthetic, source, figures, mix, estimated in BANKS:
        bank_id = connection.scalar(
            tables["banks"]
            .insert()
            .values(
                name=name,
                category=category,
                country="TN",
                is_synthetic=is_synthetic,
                data_source=source,
            )
            .returning(tables["banks"].c.id)
        )
        connection.execute(
            tables["bank_financials"]
            .insert()
            .values(
                {**NONE, **figures},
            )
            .values(bank_id=bank_id, currency="TND", financing_mix=mix, estimated=estimated)
        )
    op.bulk_insert(
        tables["stress_scenarios"],
        [
            {"name": name, "description": text, "origin": "predefined", "shocks": shocks}
            for name, text, shocks in SCENARIOS
        ],
    )
    op.execute("""
        INSERT INTO models (code, name, description) VALUES
        ('bad_loans', 'Bad loans',
         'Estimates how the bad loan ratio of a bank changes with growth, unemployment and interest rates.')
    """)
    op.execute("""
        INSERT INTO permissions (code, description) VALUES
        ('stress.use', 'Test the resistance of banks'),
        ('stress.manage', 'Change the stress scenarios shared with everyone')
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r, permissions p
        WHERE (r.name IN ('administrator', 'user') AND p.code = 'stress.use')
           OR (r.name = 'administrator' AND p.code = 'stress.manage')
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM role_permissions USING permissions
        WHERE permission_id = permissions.id AND code IN ('stress.use', 'stress.manage')
    """)
    op.execute("DELETE FROM permissions WHERE code IN ('stress.use', 'stress.manage')")
    replace_parameters(OLD_PARAMETERS)
    op.execute("""
        DELETE FROM explanations WHERE stress_run_id IS NOT NULL OR model_version_id IN (
            SELECT v.id FROM model_versions v JOIN models m ON m.id = v.model_id WHERE m.code = 'bad_loans'
        )
    """)
    op.drop_constraint(op.f("ck_explanations_one_subject"), "explanations", type_="check")
    op.drop_constraint(
        op.f("fk_explanations_stress_run_id_stress_runs"), "explanations", type_="foreignkey"
    )
    op.drop_constraint(op.f("uq_explanations_stress_run_id"), "explanations", type_="unique")
    op.drop_column("explanations", "stress_run_id")
    op.create_check_constraint(
        op.f("ck_explanations_one_subject"),
        "explanations",
        "num_nonnulls(prediction_id, model_version_id) = 1",
    )
    op.drop_index(op.f("ix_stress_runs_stress_test_id"), table_name="stress_runs")
    op.drop_table("stress_runs")
    op.drop_index(op.f("ix_stress_tests_user_id"), table_name="stress_tests")
    op.drop_table("stress_tests")
    op.drop_index(op.f("ix_stress_scenarios_user_id"), table_name="stress_scenarios")
    op.drop_table("stress_scenarios")
    op.drop_table("bank_financials")
    op.drop_table("banks")
    op.execute("""
        DELETE FROM model_versions USING models
        WHERE model_id = models.id AND models.code = 'bad_loans'
    """)
    op.execute("DELETE FROM datasets WHERE name = 'bad_loans'")
    op.execute("DELETE FROM models WHERE code = 'bad_loans'")
