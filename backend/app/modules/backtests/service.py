from collections.abc import Sequence
from datetime import date, timedelta

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import ConflictError, InvalidValueError, NotFoundError
from app.modules.backtests import engine
from app.modules.backtests.models import Backtest, BacktestResult
from app.modules.backtests.schemas import (
    BacktestRead,
    BacktestRequest,
    BacktestSummary,
    Costs,
    ResultRead,
)
from app.modules.backtests.strategies import days_needed
from app.modules.market import replay
from app.modules.market.models import Asset, EconomicObservation, EconomicSeries, PriceBar
from app.modules.parameters.service import get_decimal
from app.modules.users.models import User

MAX_SAVED = 50
SHORTEST = 30


def _load_prices(session: Session, asset: Asset, end: date) -> engine.Prices:
    rows = session.execute(
        select(PriceBar.bar_date, PriceBar.open, PriceBar.close)
        .where(PriceBar.asset_id == asset.id, PriceBar.bar_date <= end)
        .order_by(PriceBar.bar_date)
    ).all()
    return engine.Prices(
        dates=[row.bar_date for row in rows],
        open=np.array([float(row.open) for row in rows]),
        close=np.array([float(row.close) for row in rows]),
    )


def _first_day(prices: engine.Prices, data: BacktestRequest) -> int:
    """Position of the first day of the test, with enough days before it."""
    first = next((i for i, day in enumerate(prices.dates) if day >= data.start), len(prices.dates))
    needed = max(days_needed(strategy) for strategy in data.strategies)
    if first < needed:
        if len(prices.dates) <= needed:
            raise InvalidValueError("There is not enough price history for these strategies.")
        raise InvalidValueError(
            f"These strategies need {needed} days of prices before the start. "
            f"Choose {prices.dates[needed].isoformat()} or later."
        )
    if len(prices.dates) - first < SHORTEST:
        raise InvalidValueError(f"Choose a period of at least {SHORTEST} trading days.")
    return first


def _risk_free_rate(session: Session, start: date, end: date) -> float:
    """Average yield of the one-year US bond during the test."""
    value = session.scalar(
        select(func.avg(EconomicObservation.value))
        .join(EconomicSeries, EconomicSeries.id == EconomicObservation.series_id)
        .where(EconomicSeries.code == "DGS1", EconomicObservation.observed_on.between(start, end))
    )
    return 0.0 if value is None else float(value) / 100


def run_backtest(session: Session, user: User, data: BacktestRequest) -> BacktestRead:
    clock = replay.get_clock(session)
    asset = session.scalar(
        select(Asset).where(Asset.symbol == data.symbol.upper(), Asset.is_active)
    )
    if clock is None or asset is None:
        raise NotFoundError(f"Unknown asset: {data.symbol}")
    if asset.asset_class == "bond":
        raise InvalidValueError(
            "Bonds cannot be tested: their stored prices leave out the coupons."
        )
    # Today's close is not known yet in the simulation.
    if data.end >= clock.market_date:
        last = clock.market_date - timedelta(days=1)
        raise InvalidValueError(
            f"The test must end before the market date: {last.isoformat()} at the latest."
        )
    saved = session.scalar(
        select(func.count()).select_from(Backtest).where(Backtest.user_id == user.id)
    )
    if (saved or 0) >= MAX_SAVED:
        raise ConflictError(f"You have {MAX_SAVED} saved tests. Delete one first.")

    prices = _load_prices(session, asset, data.end)
    first = _first_day(prices, data)
    costs = Costs(
        commission=float(get_decimal(session, "trading.commission_rate")),
        half_spread=float(get_decimal(session, "trading.half_spread_rate")),
        slippage=float(get_decimal(session, "trading.slippage_rate")),
    )
    dates = prices.dates[first:]
    rate = _risk_free_rate(session, dates[0], dates[-1])
    cash = float(data.initial_cash)
    backtest = Backtest(
        user_id=user.id,
        asset=asset,
        start_date=dates[0],
        end_date=dates[-1],
        initial_cash=data.initial_cash,
        settings={"costs": costs.model_dump(), "risk_free_rate": rate},
        dates=[day.isoformat() for day in dates],
    )
    for strategy in data.strategies:
        run = engine.simulate(strategy, prices, first, cash, costs)
        backtest.results.append(
            BacktestResult(
                strategy_type=strategy.type,
                parameters=strategy.model_dump(exclude={"type"}),
                metrics=engine.measure(run, cash, rate).model_dump(),
                equity_curve=[round(value, 2) for value in run.values],
                trades=[trade.model_dump(mode="json") for trade in run.trades],
            )
        )
    session.add(backtest)
    session.commit()
    return _to_read(backtest)


def _get(session: Session, user: User, backtest_id: int) -> Backtest:
    backtest = session.scalar(
        select(Backtest).where(Backtest.id == backtest_id, Backtest.user_id == user.id)
    )
    if backtest is None:
        raise NotFoundError("Unknown test.")
    return backtest


def _to_summary(backtest: Backtest) -> BacktestSummary:
    return BacktestSummary(
        id=backtest.id,
        symbol=backtest.asset.symbol,
        name=backtest.asset.name,
        asset_class=backtest.asset.asset_class,
        start_date=backtest.start_date,
        end_date=backtest.end_date,
        created_at=backtest.created_at,
        strategies=[result.strategy_type for result in backtest.results],
    )


def _to_read(backtest: Backtest) -> BacktestRead:
    return BacktestRead.model_validate(
        {
            **_to_summary(backtest).model_dump(),
            **backtest.settings,
            "initial_cash": backtest.initial_cash,
            "dates": backtest.dates,
            "results": [
                ResultRead.model_validate(
                    {
                        "strategy": {"type": result.strategy_type, **result.parameters},
                        "metrics": result.metrics,
                        "values": result.equity_curve,
                        "trades": result.trades,
                    }
                )
                for result in backtest.results
            ],
        }
    )


def read_backtest(session: Session, user: User, backtest_id: int) -> BacktestRead:
    return _to_read(_get(session, user, backtest_id))


def list_backtests(session: Session, user: User) -> Sequence[BacktestSummary]:
    """Latest first. The curves and trades stay in the database."""
    rows = session.scalars(
        select(Backtest)
        .where(Backtest.user_id == user.id)
        .order_by(Backtest.id.desc())
        .options(selectinload(Backtest.results).load_only(BacktestResult.strategy_type))
    )
    return [_to_summary(row) for row in rows]


def delete_backtest(session: Session, user: User, backtest_id: int) -> None:
    session.delete(_get(session, user, backtest_id))
    session.commit()
