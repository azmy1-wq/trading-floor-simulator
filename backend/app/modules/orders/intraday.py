"""The value of a portfolio inside the last market session.

Nothing is stored at each step: the ledger says what the portfolio held at any
moment, and the replay gives the same prices again for the same day.
"""

from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.market import replay
from app.modules.market.bonds import accrued_interest
from app.modules.market.models import Asset
from app.modules.orders.models import Order, Transaction
from app.modules.portfolio.models import CashMovement
from app.modules.portfolio.schemas import IntradayPoint
from app.modules.portfolio.service import get_clock, get_portfolio
from app.modules.portfolio.valuation import money
from app.modules.users.models import User


def _accrued(asset: Asset, moment: replay.Moment) -> Decimal:
    if asset.bond is None:
        return Decimal(0)
    bond = asset.bond
    interest = accrued_interest(
        float(bond.coupon_rate), bond.coupon_frequency, bond.maturity_date, moment.day
    )
    return Decimal(str(interest)).quantize(Decimal("0.000001"))


def read_intraday(session: Session, user: User, portfolio_id: int) -> list[IntradayPoint]:
    portfolio = get_portfolio(session, user, portfolio_id, steady=True)
    clock = get_clock(session)
    now = replay.market_time(clock)
    ledger = session.execute(
        select(CashMovement.market_time, CashMovement.amount, CashMovement.kind).where(
            CashMovement.portfolio_id == portfolio.id
        )
    ).all()
    trades = (
        session.scalars(
            select(Transaction).join(Transaction.order).where(Order.portfolio_id == portfolio.id)
        )
        .unique()
        .all()
    )
    # After a restart of the market, the ledger is in the future: no past to rebuild.
    if not ledger or any(moved_at > now for moved_at, _, _ in ledger):
        return []
    opened = min(moved_at for moved_at, _, _ in ledger)
    # A deposit counts from the start, as in the daily values.
    movements = [(opened if kind == "deposit" else at, amount) for at, amount, kind in ledger]
    assets = {trade.order.asset_id: trade.order.asset for trade in trades}
    moments = [m for m in replay.last_session(session, clock) if m.time >= opened]
    prices = replay.session_prices(session, list(assets.values()), moments)
    points = []
    for index, moment in enumerate(moments):
        held: dict[int, Decimal] = defaultdict(Decimal)
        for trade in trades:
            if trade.market_time <= moment.time:
                sign = 1 if trade.order.side == "buy" else -1
                held[trade.order.asset_id] += sign * trade.quantity
        value = sum((amount for at, amount in movements if at <= moment.time), Decimal(0))
        for asset_id, quantity in held.items():
            price = prices[asset_id][index]
            if quantity and price is not None:
                value += money(quantity * (price + _accrued(assets[asset_id], moment)))
        points.append(IntradayPoint(time=moment.time, value=float(value)))
    return points
