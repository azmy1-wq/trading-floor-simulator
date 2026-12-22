from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.modules.audit import service as audit
from app.modules.market.models import Asset
from app.modules.orders import service as orders
from app.modules.orders.execution import execution_price
from app.modules.portfolio import service as portfolios
from app.modules.portfolio.models import Portfolio
from app.modules.portfolio.valuation import AssetPrice, holdings_value, load_prices
from app.modules.predictions.service import latest_chances
from app.modules.recommendations import optimizer
from app.modules.recommendations.models import Recommendation
from app.modules.recommendations.schemas import (
    Comparison,
    Line,
    Measures,
    OrderOutcome,
    Profile,
    RecommendationRead,
)
from app.modules.risk import metrics
from app.modules.risk import service as risk
from app.modules.users.models import User

# Part of the money invested, and weight given to the risk.
PROFILES: dict[Profile, tuple[float, float]] = {
    "cautious": (0.5, 20.0),
    "balanced": (0.75, 10.0),
    "bold": (0.9, 5.0),
}
HORIZON = 5
# Days that a prediction stays usable: a long weekend.
FRESH = timedelta(days=5)
# Prices move between the calculation and the orders: keep a distance from the limits.
SAFETY = 0.95
# Part of the return implied by a prediction that is believed. The model is barely better
# than chance: believing it fully would put everything in three or four assets.
TRUST = 0.1
# Smaller changes cost more in fees than they bring.
SMALLEST_TRADE = 0.01
SHOWN = 10
STEP = Decimal("0.0001")


def _get_portfolio(session: Session, user: User, portfolio_id: int, lock: bool) -> Portfolio:
    portfolio = portfolios.get_portfolio(session, user, portfolio_id, lock=lock)
    if portfolio.purpose == "agent":
        raise ConflictError("The agent manages this portfolio alone. Choose another one.")
    return portfolio


def _measure(weights: optimizer.Array, returns: optimizer.Array) -> Measures:
    invested = float(weights.sum())
    daily = metrics.historical_pnl(weights, returns)
    return Measures(
        cash=max(0.0, 1 - invested),
        volatility=metrics.annual_volatility(daily),
        value_at_risk=metrics.value_at_risk(daily),
        equivalent_holdings=1 / metrics.herfindahl(weights / invested) if invested > 0 else None,
    )


def propose(
    session: Session, user: User, portfolio_id: int, profile: Profile
) -> RecommendationRead:
    portfolio = _get_portfolio(session, user, portfolio_id, lock=False)
    today = portfolios.get_clock(session).market_date
    prices = load_prices(session, today)
    held = {
        p.asset_id: prices[p.asset_id].value(p.quantity)
        for p in portfolios.open_positions(session, portfolio)
    }
    total = portfolio.cash_balance + sum(held.values(), Decimal(0))
    assets = [
        asset
        for asset in session.scalars(select(Asset).order_by(Asset.symbol)).unique()
        if asset.id in prices and (asset.is_active or asset.id in held)
    ]
    history = risk.load_returns(session, [asset.id for asset in assets], today)
    if history is None:
        raise ConflictError("There is not enough price history to measure the risk.")
    returns = history[:, :-1]
    current = np.array([float(held.get(asset.id, Decimal(0)) / total) for asset in assets])
    limits = risk.get_limits(session, portfolio)
    highest = np.full(len(assets), float(limits.position) * SAFETY)
    for index, asset in enumerate(assets):
        if not asset.is_active:
            # A hidden asset can only be kept or sold.
            highest[index] = min(highest[index], current[index])
    names = sorted({asset.asset_class for asset in assets})
    groups = [
        np.array([i for i, asset in enumerate(assets) if asset.asset_class == name])
        for name in names
    ]
    version_id, chances = latest_chances(session, FRESH)
    spread = optimizer.covariance(returns)
    deviations = np.sqrt(np.diag(spread))
    expected = np.array(
        [
            TRUST
            * optimizer.expected_return(*chances[asset.id], float(deviation) * HORIZON**0.5)
            / HORIZON
            if asset.id in chances
            else 0.0
            for asset, deviation in zip(assets, deviations, strict=True)
        ]
    )
    invested, aversion = PROFILES[profile]
    target = optimizer.optimise(
        expected,
        spread,
        aversion,
        optimizer.Bounds(highest, groups, float(limits.asset_class) * SAFETY, invested),
    )
    trades = np.where(np.abs(target - current) >= SMALLEST_TRADE, target - current, 0.0)
    # A position that must disappear is sold, however small.
    trades = np.where((target == 0) & (current > 0), -current, trades)
    lines = [
        Line(
            asset_id=asset.id,
            symbol=asset.symbol,
            name=asset.name,
            asset_class=asset.asset_class,
            current=float(now),
            target=float(now + trade),
            trade=round(float(trade) * float(total), 2),
            volatility=float(deviation) * metrics.TRADING_DAYS**0.5,
            probability=chances[asset.id][0] if asset.id in chances else None,
            usual=chances[asset.id][1] if asset.id in chances else None,
        )
        for asset, now, trade, deviation in zip(assets, current, trades, deviations, strict=True)
        if now > 0 or trade != 0
    ]
    costs = orders.get_costs(session)
    rate = float(costs.commission + costs.half_spread + costs.slippage)
    recommendation = Recommendation(
        portfolio_id=portfolio.id,
        model_version_id=version_id,
        profile=profile,
        market_day=today,
        total_value=total,
        lines=[line.model_dump() for line in sorted(lines, key=lambda line: -line.target)],
        measures=Comparison(
            before=_measure(current, returns),
            after=_measure(current + trades, returns),
            fees=round(float(np.abs(trades).sum()) * float(total) * rate, 2),
        ).model_dump(),
        status="proposed",
        results=[],
    )
    session.add(recommendation)
    session.commit()
    return _to_read(recommendation, today)


def _to_read(item: Recommendation, today: date) -> RecommendationRead:
    return RecommendationRead.model_validate(
        {
            "id": item.id,
            "portfolio_id": item.portfolio_id,
            "profile": item.profile,
            "market_day": item.market_day,
            "created_at": item.created_at,
            "total_value": item.total_value,
            "uses_model": item.model_version_id is not None,
            "status": item.status,
            "is_outdated": item.market_day != today,
            "lines": item.lines,
            "measures": item.measures,
            "results": item.results,
        }
    )


def list_recommendations(
    session: Session, user: User, portfolio_id: int
) -> list[RecommendationRead]:
    portfolio = _get_portfolio(session, user, portfolio_id, lock=False)
    today = portfolios.get_clock(session).market_date
    rows = session.scalars(
        select(Recommendation)
        .where(Recommendation.portfolio_id == portfolio.id)
        .order_by(Recommendation.id.desc())
        .limit(SHOWN)
    )
    return [_to_read(row, today) for row in rows]


def _get_open(
    session: Session, user: User, portfolio_id: int, recommendation_id: int
) -> tuple[Portfolio, Recommendation]:
    portfolio = _get_portfolio(session, user, portfolio_id, lock=True)
    item = session.get(Recommendation, recommendation_id, populate_existing=True)
    if item is None or item.portfolio_id != portfolio.id:
        raise NotFoundError("Unknown recommendation.")
    if item.status != "proposed":
        raise ConflictError("This recommendation is already closed.")
    return portfolio, item


def dismiss(
    session: Session, user: User, portfolio_id: int, recommendation_id: int
) -> RecommendationRead:
    _, item = _get_open(session, user, portfolio_id, recommendation_id)
    item.status = "dismissed"
    session.commit()
    return _to_read(item, portfolios.get_clock(session).market_date)


def accept(
    session: Session, user: User, portfolio_id: int, recommendation_id: int, ip: str | None
) -> RecommendationRead:
    """Send the orders, sales first. Each one goes through the usual risk check."""
    portfolio, item = _get_open(session, user, portfolio_id, recommendation_id)
    clock = portfolios.get_clock(session)
    if item.market_day != clock.market_date:
        raise ConflictError("Prices have changed since that day. Ask for a new recommendation.")
    prices = load_prices(session, clock.market_date)
    positions = {p.asset_id: p.quantity for p in portfolios.open_positions(session, portfolio)}
    total = portfolio.cash_balance + holdings_value(
        portfolios.open_positions(session, portfolio), prices
    )
    outcomes = []
    lines = [Line.model_validate(line) for line in item.lines]
    for line in sorted(lines, key=lambda line: line.trade):
        if line.trade == 0:
            continue
        price, owned = prices[line.asset_id], positions.get(line.asset_id, Decimal(0))
        # The target counts, not the trade: prices moved a little since the calculation.
        change = Decimal(str(line.target)) * total - price.value(owned)
        side = "buy" if line.trade > 0 else "sell"
        quantity = _quantity(session, price, side, change)
        if side == "sell":
            quantity = owned if line.target == 0 else min(quantity, owned)
        if quantity <= 0:
            continue
        if not price.is_trading:
            outcomes.append(
                OrderOutcome.model_validate(
                    {
                        "symbol": line.symbol,
                        "side": side,
                        "status": "closed",
                        "quantity": float(quantity),
                        "reasons": ["Not traded today."],
                    }
                )
            )
            continue
        order = orders.submit(
            session,
            portfolio,
            prices,
            clock,
            asset_id=line.asset_id,
            side=side,
            order_type="market",
            quantity=quantity,
            limit=None,
            origin="user",
            key=uuid4(),
        )
        # Refreshing would lose a refusal that is not written yet.
        session.flush()
        session.refresh(order)
        check = order.risk_check
        outcomes.append(
            OrderOutcome.model_validate(
                {
                    "symbol": line.symbol,
                    "side": side,
                    "status": order.status,
                    "quantity": float(quantity),
                    "reasons": check.reasons if check else [],
                }
            )
        )
    item.status = "accepted"
    item.results = [outcome.model_dump() for outcome in outcomes]
    audit.record(
        session,
        "recommendation.accepted",
        "portfolio",
        user_id=user.id,
        entity_id=portfolio.id,
        after={"recommendation": item.id, "orders": len(outcomes)},
        ip=ip,
    )
    session.commit()
    return _to_read(item, clock.market_date)


def _quantity(session: Session, price: AssetPrice, side: str, change: Decimal) -> Decimal:
    """Quantity for an amount of money, costs included for a purchase."""
    if side == "sell":
        return max(-change, Decimal(0)) / price.full_price // STEP * STEP
    costs = orders.get_costs(session)
    unit = execution_price(price.price, "buy", "market", costs) + price.accrued
    return max(change, Decimal(0)) / (unit * (1 + costs.commission)) // STEP * STEP
