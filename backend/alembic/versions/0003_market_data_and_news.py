"""Add market data, news, background jobs and the simulated clock.

Revision ID: 0003
Revises: 0002
"""

from datetime import date

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

PERMISSIONS = {
    "market.read": "See prices, economic data and news",
    "data.manage": "Import data, choose assets and news, control the market replay",
}
GRANTS = [
    ("administrator", "market.read"),
    ("administrator", "data.manage"),
    ("user", "market.read"),
]

PARAMETERS = [
    ("market.step_seconds", "5", "Seconds between two price updates (24 updates per market day)"),
    ("market.replay_days", "250", "Trading days replayed after a restart"),
]

# Symbol, name, class, sector, unit, name at Yahoo Finance. Everything is in USD.
ASSETS = [
    ("AAPL", "Apple", "stock", "Technology", "share", "AAPL"),
    ("MSFT", "Microsoft", "stock", "Technology", "share", "MSFT"),
    ("NVDA", "NVIDIA", "stock", "Technology", "share", "NVDA"),
    ("AMZN", "Amazon", "stock", "Consumer", "share", "AMZN"),
    ("GOOGL", "Alphabet", "stock", "Communication", "share", "GOOGL"),
    ("JPM", "JPMorgan Chase", "stock", "Finance", "share", "JPM"),
    ("JNJ", "Johnson & Johnson", "stock", "Health", "share", "JNJ"),
    ("XOM", "Exxon Mobil", "stock", "Energy", "share", "XOM"),
    ("KO", "Coca-Cola", "stock", "Consumer", "share", "KO"),
    ("SPY", "S&P 500 fund (SPDR)", "stock", "Fund", "share", "SPY"),
    ("GOLD", "Gold (futures)", "commodity", None, "troy ounce", "GC=F"),
    ("SILVER", "Silver (futures)", "commodity", None, "troy ounce", "SI=F"),
    ("OIL", "WTI crude oil (futures)", "commodity", None, "barrel", "CL=F"),
    ("GAS", "Natural gas (futures)", "commodity", None, "million BTU", "NG=F"),
    ("EURUSD", "Euro", "currency", None, "euro", "EURUSD=X"),
    ("GBPUSD", "British pound", "currency", None, "pound", "GBPUSD=X"),
    ("AUDUSD", "Australian dollar", "currency", None, "Australian dollar", "AUDUSD=X"),
    ("NZDUSD", "New Zealand dollar", "currency", None, "New Zealand dollar", "NZDUSD=X"),
]
# Reference bonds: real yields, but invented coupons and dates.
BONDS = [
    (
        "BOND2030",
        "US government reference bond 2030",
        0.0375,
        date(2020, 11, 15),
        date(2030, 11, 15),
    ),
    (
        "BOND2036",
        "US government reference bond 2036",
        0.0400,
        date(2020, 11, 15),
        date(2036, 11, 15),
    ),
    (
        "BOND2046",
        "US government reference bond 2046",
        0.0450,
        date(2020, 11, 15),
        date(2046, 11, 15),
    ),
]
# Code at FRED, name, unit, days before publication (longest usual delay).
SERIES = [
    ("DGS1", "US government yield, 1 year", "%", 1),
    ("DGS2", "US government yield, 2 years", "%", 1),
    ("DGS5", "US government yield, 5 years", "%", 1),
    ("DGS10", "US government yield, 10 years", "%", 1),
    ("DGS30", "US government yield, 30 years", "%", 1),
    ("VIXCLS", "VIX, expected volatility of US shares", "index", 1),
    ("FEDFUNDS", "Federal Reserve interest rate", "%", 35),
    ("UNRATE", "US unemployment rate", "%", 40),
    ("CPIAUCSL", "US consumer price index", "1982-84 = 100", 46),
    ("GDPC1", "US real gross domestic product", "billion USD (2017)", 121),
]


def upgrade() -> None:
    op.create_table(
        "assets",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("symbol", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("asset_class", sa.String(length=20), nullable=False),
        sa.Column("sector", sa.String(length=80), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("unit", sa.String(length=40), nullable=False),
        sa.Column("provider_symbol", sa.String(length=30), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "asset_class IN ('stock', 'bond', 'commodity', 'currency')",
            name=op.f("ck_assets_asset_class"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assets")),
        sa.UniqueConstraint("symbol", name=op.f("uq_assets_symbol")),
    )
    op.create_table(
        "economic_series",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("country", sa.String(length=2), nullable=True),
        sa.Column("unit", sa.String(length=30), nullable=False),
        sa.Column("publication_days", sa.SmallInteger(), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_economic_series")),
        sa.UniqueConstraint("code", name=op.f("uq_economic_series_code")),
    )
    op.create_table(
        "market_clock",
        sa.Column("id", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("market_date", sa.Date(), nullable=False),
        sa.Column("step", sa.SmallInteger(), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('running', 'paused', 'finished')", name=op.f("ck_market_clock_status")
        ),
        sa.CheckConstraint("id = 1", name=op.f("ck_market_clock_single_row")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_market_clock")),
    )
    op.create_table(
        "news_articles",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("source", sa.String(length=100), nullable=False),
        sa.Column("language", sa.String(length=2), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_visible", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_news_articles")),
        sa.UniqueConstraint("url", name=op.f("uq_news_articles_url")),
    )
    op.create_index(
        op.f("ix_news_articles_published_at"), "news_articles", ["published_at"], unique=False
    )
    op.create_table(
        "worker_heartbeats",
        sa.Column("name", sa.String(length=40), nullable=False),
        sa.Column("seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("name", name=op.f("pk_worker_heartbeats")),
    )
    op.create_table(
        "bond_details",
        sa.Column("asset_id", sa.BigInteger(), nullable=False),
        sa.Column("issuer", sa.String(length=200), nullable=False),
        sa.Column("face_value", sa.Numeric(precision=18, scale=2), nullable=False),
        sa.Column("coupon_rate", sa.Numeric(precision=8, scale=5), nullable=False),
        sa.Column("coupon_frequency", sa.SmallInteger(), nullable=False),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("maturity_date", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(
            ["asset_id"], ["assets.id"], name=op.f("fk_bond_details_asset_id_assets")
        ),
        sa.PrimaryKeyConstraint("asset_id", name=op.f("pk_bond_details")),
    )
    op.create_table(
        "economic_observations",
        sa.Column("series_id", sa.BigInteger(), nullable=False),
        sa.Column("observed_on", sa.Date(), nullable=False),
        sa.Column("value", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.ForeignKeyConstraint(
            ["series_id"],
            ["economic_series.id"],
            name=op.f("fk_economic_observations_series_id_economic_series"),
        ),
        sa.PrimaryKeyConstraint("series_id", "observed_on", name=op.f("pk_economic_observations")),
    )
    op.create_table(
        "fundamentals",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("asset_id", sa.BigInteger(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("period_type", sa.String(length=10), nullable=False),
        sa.Column("published_at", sa.Date(), nullable=False),
        sa.Column("revenue", sa.Numeric(precision=24, scale=2), nullable=True),
        sa.Column("net_income", sa.Numeric(precision=24, scale=2), nullable=True),
        sa.Column("total_assets", sa.Numeric(precision=24, scale=2), nullable=True),
        sa.Column("total_debt", sa.Numeric(precision=24, scale=2), nullable=True),
        sa.Column("equity", sa.Numeric(precision=24, scale=2), nullable=True),
        sa.Column("shares", sa.Numeric(precision=24, scale=0), nullable=True),
        sa.Column("eps", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["asset_id"], ["assets.id"], name=op.f("fk_fundamentals_asset_id_assets")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_fundamentals")),
        sa.UniqueConstraint(
            "asset_id", "period_end", "period_type", name=op.f("uq_fundamentals_asset_id")
        ),
    )
    op.create_table(
        "latest_quotes",
        sa.Column("asset_id", sa.BigInteger(), nullable=False),
        sa.Column("price", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("previous_close", sa.Numeric(precision=18, scale=6), nullable=True),
        sa.Column("day_open", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("day_high", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("day_low", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("is_trading", sa.Boolean(), nullable=False),
        sa.Column("mode", sa.String(length=10), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("quoted_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["asset_id"], ["assets.id"], name=op.f("fk_latest_quotes_asset_id_assets")
        ),
        sa.PrimaryKeyConstraint("asset_id", name=op.f("pk_latest_quotes")),
    )
    op.create_table(
        "news_assets",
        sa.Column("article_id", sa.BigInteger(), nullable=False),
        sa.Column("asset_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["article_id"],
            ["news_articles.id"],
            name=op.f("fk_news_assets_article_id_news_articles"),
        ),
        sa.ForeignKeyConstraint(
            ["asset_id"], ["assets.id"], name=op.f("fk_news_assets_asset_id_assets")
        ),
        sa.PrimaryKeyConstraint("article_id", "asset_id", name=op.f("pk_news_assets")),
    )
    op.create_index(op.f("ix_news_assets_asset_id"), "news_assets", ["asset_id"], unique=False)
    op.create_table(
        "price_bars",
        sa.Column("asset_id", sa.BigInteger(), nullable=False),
        sa.Column("bar_date", sa.Date(), nullable=False),
        sa.Column("open", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("high", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("low", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("close", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("adjusted_close", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("volume", sa.Numeric(precision=24, scale=4), nullable=True),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.ForeignKeyConstraint(
            ["asset_id"], ["assets.id"], name=op.f("fk_price_bars_asset_id_assets")
        ),
        sa.PrimaryKeyConstraint("asset_id", "bar_date", name=op.f("pk_price_bars")),
    )
    op.create_table(
        "jobs",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=True),
        sa.Column("job_type", sa.String(length=40), nullable=False),
        sa.Column(
            "parameters", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False
        ),
        sa.Column("status", sa.String(length=15), server_default="queued", nullable=False),
        sa.Column("result", postgresql.JSONB(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'done', 'failed')", name=op.f("ck_jobs_status")
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_jobs_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_jobs")),
    )
    op.create_index(
        "ix_jobs_waiting",
        "jobs",
        ["id"],
        unique=False,
        postgresql_where=sa.text("status = 'queued'"),
    )
    _insert_defaults()


def _insert_defaults() -> None:
    connection = op.get_bind()
    for code, description in PERMISSIONS.items():
        connection.execute(
            sa.text("INSERT INTO permissions (code, description) VALUES (:code, :description)"),
            {"code": code, "description": description},
        )
    for role, code in GRANTS:
        connection.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id, permission_id) "
                "SELECT r.id, p.id FROM roles r, permissions p WHERE r.name = :role AND p.code = :code"
            ),
            {"role": role, "code": code},
        )
    for key, value, description in PARAMETERS:
        connection.execute(
            sa.text(
                "INSERT INTO system_parameters (key, value, description) "
                "VALUES (:key, to_jsonb(CAST(:value AS text)), :description)"
            ),
            {"key": key, "value": value, "description": description},
        )
    insert_asset = sa.text(
        "INSERT INTO assets (symbol, name, asset_class, sector, currency, unit, provider_symbol) "
        "VALUES (:symbol, :name, :class, :sector, 'USD', :unit, :provider) RETURNING id"
    )
    for row in ASSETS:
        names = ("symbol", "name", "class", "sector", "unit", "provider")
        connection.execute(insert_asset, dict(zip(names, row, strict=True)))
    for symbol, name, coupon, issued, maturity in BONDS:
        asset_id = connection.execute(
            insert_asset,
            {
                "symbol": symbol,
                "name": name,
                "class": "bond",
                "sector": "Government",
                "unit": "100 USD of face value",
                "provider": None,
            },
        ).scalar_one()
        connection.execute(
            sa.text(
                "INSERT INTO bond_details VALUES "
                "(:id, 'US Treasury (reference)', 100, :coupon, 2, :issued, :maturity)"
            ),
            {"id": asset_id, "coupon": coupon, "issued": issued, "maturity": maturity},
        )
    for code, name, unit, days in SERIES:
        connection.execute(
            sa.text(
                "INSERT INTO economic_series (code, name, country, unit, publication_days) "
                "VALUES (:code, :name, 'US', :unit, :days)"
            ),
            {"code": code, "name": name, "unit": unit, "days": days},
        )


def downgrade() -> None:
    connection = op.get_bind()
    codes, keys = list(PERMISSIONS), [key for key, _, _ in PARAMETERS]
    connection.execute(
        sa.text(
            "DELETE FROM role_permissions USING permissions "
            "WHERE permission_id = permissions.id AND code = ANY(:codes)"
        ),
        {"codes": codes},
    )
    connection.execute(
        sa.text("DELETE FROM permissions WHERE code = ANY(:codes)"), {"codes": codes}
    )
    connection.execute(
        sa.text("DELETE FROM system_parameters WHERE key = ANY(:keys)"), {"keys": keys}
    )
    op.drop_index(
        "ix_jobs_waiting", table_name="jobs", postgresql_where=sa.text("status = 'queued'")
    )
    op.drop_table("jobs")
    op.drop_table("price_bars")
    op.drop_index(op.f("ix_news_assets_asset_id"), table_name="news_assets")
    op.drop_table("news_assets")
    op.drop_table("latest_quotes")
    op.drop_table("fundamentals")
    op.drop_table("economic_observations")
    op.drop_table("bond_details")
    op.drop_table("worker_heartbeats")
    op.drop_index(op.f("ix_news_articles_published_at"), table_name="news_articles")
    op.drop_table("news_articles")
    op.drop_table("market_clock")
    op.drop_table("economic_series")
    op.drop_table("assets")
