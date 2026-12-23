"""Applies the risk formulas to portfolios and to orders before execution."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.market import replay
from app.modules.market.bonds import curve_yield, value_bond
from app.modules.market.models import Asset, PriceBar
from app.modules.market.service import latest_curve
from app.modules.parameters.service import get_decimal
from app.modules.portfolio.models import Portfolio
from app.modules.portfolio.service import (
    daily_values,
    get_clock,
    get_portfolio,
    open_positions,
)
from app.modules.portfolio.valuation import AssetPrice, load_prices
from app.modules.risk import metrics
from app.modules.risk.metrics import Array
from app.modules.risk.schemas import CorrelationMatrix, Exposure, RiskRead
from app.modules.users.models import User

HISTORY_DAYS = 250
MIN_HISTORY = 60
# Fewer daily values than this give a meaningless Sharpe ratio.
MIN_PERFORMANCE = 20
# An order that uses more than this part of a limit is accepted with a warning.
WARNING_LEVEL = Decimal("0.8")


# As on the screens.
CLASS_NAMES = {
    "stock": "Shares",
    "bond": "Bonds",
    "commodity": "Commodities",
    "currency": "Currencies",
}


@dataclass(frozen=True)
class Limits:
    position: Decimal
    asset_class: Decimal
    daily_var: Decimal


@dataclass
class Assessment:
    """Result of a pre-trade check."""

    decision: str = "accept"
    reasons: list[str] = field(default_factory=list)
    position_share: Decimal | None = None
    class_share: Decimal | None = None
    var_share: Decimal | None = None

    def reject(self, reason: str) -> None:
        self.decision = "reject"
        self.reasons.append(reason)

    def compare(self, label: str, share: Decimal, limit: Decimal) -> None:
        if share > limit:
            self.reject(f"{label} would be {share:.2%} of the portfolio. The limit is {limit:.2%}.")
        elif share > limit * WARNING_LEVEL:
            if self.decision == "accept":
                self.decision = "warn"
            self.reasons.append(
                f"{label} would be {share:.1%} of the portfolio, close to the limit of {limit:.1%}."
            )


def platform_limits(session: Session) -> Limits:
    return Limits(
        position=get_decimal(session, "risk.max_position_share"),
        asset_class=get_decimal(session, "risk.max_class_share"),
        daily_var=get_decimal(session, "risk.max_daily_var_share"),
    )


def get_limits(session: Session, portfolio: Portfolio) -> Limits:
    """The limits of the portfolio, or those of the platform."""
    usual = platform_limits(session)
    own = (portfolio.max_position_share, portfolio.max_class_share, portfolio.max_daily_var_share)
    return Limits(
        position=usual.position if own[0] is None else own[0],
        asset_class=usual.asset_class if own[1] is None else own[1],
        daily_var=usual.daily_var if own[2] is None else own[2],
    )


def load_returns(session: Session, asset_ids: list[int], before: date) -> Array | None:
    """Daily returns before a date: one column per asset, then the benchmark.

    Days follow the benchmark's calendar. An asset that did not trade on one of
    them keeps its previous price. None when an asset has too little history.
    """
    benchmark_id = session.scalar(select(Asset.id).where(Asset.symbol == replay.CALENDAR_SYMBOL))
    if benchmark_id is None:
        return None
    columns = [*asset_ids, benchmark_id]
    closes: dict[int, dict[date, float]] = defaultdict(dict)
    for asset_id, day, close in session.execute(
        select(PriceBar.asset_id, PriceBar.bar_date, PriceBar.adjusted_close).where(
            PriceBar.asset_id.in_(columns),
            PriceBar.bar_date < before,
            PriceBar.bar_date >= before - timedelta(days=HISTORY_DAYS * 2),
        )
    ):
        closes[asset_id][day] = float(close)
    rows: list[list[float]] = []
    current: dict[int, float] = {}
    for day in sorted(set().union(*closes.values())):
        for asset_id in closes:
            if day in closes[asset_id]:
                current[asset_id] = closes[asset_id][day]
        if day in closes[benchmark_id] and len(current) == len(set(columns)):
            rows.append([current[asset_id] for asset_id in columns])
    rows = rows[-(HISTORY_DAYS + 1) :]
    if len(rows) <= MIN_HISTORY:
        return None
    return metrics.daily_returns(np.array(rows))


def assess(
    session: Session,
    portfolio: Portfolio,
    holdings: dict[int, Decimal],
    cash: Decimal,
    prices: dict[int, AssetPrice],
    bought_id: int,
) -> Assessment:
    """Check the portfolio as it would be after a purchase."""
    result = Assessment()
    if cash < 0:
        result.reject(f"Not enough cash: ${-cash:,.2f} is missing.")
        return result
    limits = get_limits(session, portfolio)
    values = {asset_id: prices[asset_id].value(q) for asset_id, q in holdings.items() if q}
    total = cash + sum(values.values(), Decimal(0))
    bought = prices[bought_id]
    result.position_share = values.get(bought_id, Decimal(0)) / total
    result.class_share = (
        sum(
            (v for i, v in values.items() if prices[i].asset_class == bought.asset_class),
            Decimal(0),
        )
        / total
    )
    result.compare(bought.symbol, result.position_share, limits.position)
    result.compare(
        f"The class “{CLASS_NAMES[bought.asset_class]}”", result.class_share, limits.asset_class
    )
    returns = load_returns(session, list(values), get_clock(session).market_date)
    if returns is None:
        result.reasons.append("The daily risk could not be measured: too little price history.")
        return result
    pnl = metrics.historical_pnl(np.array([float(v) for v in values.values()]), returns[:, :-1])
    result.var_share = Decimal(str(metrics.value_at_risk(pnl))) / total
    result.compare("The daily Value at Risk", result.var_share, limits.daily_var)
    return result


def _exposures(values: dict[str, float], total: float, limit: Decimal | None) -> list[Exposure]:
    return [
        Exposure(
            name=name,
            value=value,
            share=value / total,
            limit=None if limit is None else float(limit),
        )
        for name, value in sorted(values.items(), key=lambda item: -item[1])
    ]


def read_risk(session: Session, user: User, portfolio_id: int) -> RiskRead:
    portfolio = get_portfolio(session, user, portfolio_id)
    today = get_clock(session).market_date
    prices = load_prices(session, today)
    positions = open_positions(session, portfolio)
    limits = get_limits(session, portfolio)
    values = np.array([float(prices[p.asset_id].value(p.quantity)) for p in positions])
    cash = float(portfolio.cash_balance)
    total = cash + float(values.sum())

    by_asset: dict[str, float] = {}
    by_class: dict[str, float] = defaultdict(float)
    # Holding euros means depending on the euro: a currency position is not dollars.
    by_currency: dict[str, float] = defaultdict(float, {portfolio.currency: cash})
    durations: list[tuple[float, float]] = []
    curve = latest_curve(session, today - timedelta(days=1))
    for position, value in zip(positions, values.tolist(), strict=True):
        asset = position.asset
        by_asset[asset.symbol] = value
        by_class[asset.asset_class] += value
        held = asset.symbol[:3] if asset.asset_class == "currency" else asset.currency
        by_currency[held] += value
        if asset.bond is not None and curve:
            bond = asset.bond
            years = (bond.maturity_date - today).days / 365.25
            duration = value_bond(
                float(bond.coupon_rate),
                bond.coupon_frequency,
                bond.maturity_date,
                today,
                curve_yield(curve, years),
            ).modified_duration
            durations.append((value, duration))

    result = RiskRead(
        history_days=0,
        value_at_risk=None,
        value_at_risk_share=None,
        value_at_risk_limit=float(limits.daily_var),
        expected_shortfall=None,
        volatility=None,
        beta=None,
        bond_duration=sum(v * d for v, d in durations) / sum(v for v, _ in durations)
        if durations
        else None,
        sharpe_ratio=None,
        max_drawdown=None,
        performance_days=0,
        herfindahl=None,
        equivalent_holdings=None,
        by_asset=_exposures(by_asset, total, limits.position),
        by_class=_exposures(by_class, total, limits.asset_class),
        by_currency=_exposures(by_currency, total, None),
        correlation=None,
    )

    if positions:
        result.herfindahl = metrics.herfindahl(values / values.sum())
        result.equivalent_holdings = 1 / result.herfindahl
        returns = load_returns(session, [p.asset_id for p in positions], today)
        if returns is not None:
            pnl = metrics.historical_pnl(values, returns[:, :-1])
            result.history_days = len(pnl)
            result.value_at_risk = metrics.value_at_risk(pnl)
            result.value_at_risk_share = result.value_at_risk / total
            result.expected_shortfall = metrics.expected_shortfall(pnl)
            result.volatility = metrics.annual_volatility(pnl / total)
            result.beta = metrics.beta(pnl / total, returns[:, -1])
            if len(positions) > 1:
                matrix = metrics.correlation(returns[:, :-1])
                result.correlation = CorrelationMatrix(
                    symbols=[p.asset.symbol for p in positions],
                    values=[[None if np.isnan(x) else float(x) for x in row] for row in matrix],
                )

    history = np.array(
        [float(portfolio.initial_cash)] + [v for _, v in daily_values(session, portfolio)]
    )
    result.performance_days = len(history) - 1
    if len(history) > 1:
        result.max_drawdown = metrics.max_drawdown(history)
    if result.performance_days >= MIN_PERFORMANCE and curve:
        result.sharpe_ratio = metrics.sharpe_ratio(
            metrics.daily_returns(history), curve_yield(curve, 1) / 100
        )
    return result
