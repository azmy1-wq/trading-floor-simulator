"""Uses real, separate transactions: the usual test session is a single one."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.modules.market.models import Asset, LatestQuote, MarketClock
from app.modules.orders import service as orders
from app.modules.orders.schemas import OrderCreate
from app.modules.portfolio import service as portfolios
from app.modules.portfolio.models import Portfolio
from app.modules.users.models import User
from app.modules.users.service import get_role

PROTECTED = ("cash_movements", "transactions", "audit_logs")
WRITTEN = (
    "cash_movements, transactions, risk_checks, orders, positions, portfolio_snapshots, "
    "agent_decisions, agents, recommendations, exercise_attempts, challenge_participants, "
    "portfolios, audit_logs, latest_quotes, market_clock"
)


@pytest.fixture
def portfolio_id(database: None) -> Iterator[int]:
    with Session(get_engine()) as session:
        user = User(
            role=get_role(session, "user"),
            username="parallel",
            email="parallel@example.com",
            email_lookup=b"parallel",
            password_hash="unused",  # noqa: S106
            experience_level="beginner",
        )
        asset_id = session.scalars(select(Asset.id).where(Asset.symbol == "AAPL")).one()
        session.add_all(
            [
                user,
                MarketClock(id=1, market_date=date(2026, 1, 5), step=0, status="running"),
                LatestQuote(
                    asset_id=asset_id,
                    price=Decimal(100),
                    day_open=Decimal(100),
                    day_high=Decimal(100),
                    day_low=Decimal(100),
                    is_trading=True,
                    mode="replay",
                    source="test",
                    quoted_at=datetime.now(UTC),
                ),
            ]
        )
        session.commit()
        portfolio = portfolios.create_portfolio(session, user, "Main", None)
        portfolio.max_position_share = portfolio.max_class_share = Decimal(1)
        session.commit()
        created = portfolio.id
    yield created
    with get_engine().begin() as connection:
        for table in PROTECTED:
            connection.execute(text(f"ALTER TABLE {table} DISABLE TRIGGER USER"))
        connection.execute(text(f"TRUNCATE {WRITTEN}"))
        connection.execute(text("DELETE FROM users WHERE username = 'parallel'"))
        for table in PROTECTED:
            connection.execute(text(f"ALTER TABLE {table} ENABLE TRIGGER USER"))


def test_simultaneous_orders_cannot_overspend(portfolio_id: int) -> None:
    def buy(_: int) -> str:
        with Session(get_engine()) as session:
            portfolio = session.get_one(Portfolio, portfolio_id)
            user = session.get_one(User, portfolio.user_id)
            order = OrderCreate(
                symbol="AAPL", side="buy", quantity=Decimal(400), idempotency_key=uuid4()
            )
            return orders.place_order(session, user, portfolio_id, order, None).status

    with ThreadPoolExecutor(5) as pool:
        statuses = list(pool.map(buy, range(5)))
    # Each order costs 40% of the cash: only two can pass.
    assert sorted(statuses) == ["filled", "filled", "rejected", "rejected", "rejected"]
    with Session(get_engine()) as session:
        assert session.get_one(Portfolio, portfolio_id).cash_balance == Decimal("19839.92")
