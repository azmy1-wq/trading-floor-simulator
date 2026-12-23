from collections.abc import Sequence
from datetime import UTC, date, datetime

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ConflictError, InvalidValueError, NotFoundError
from app.modules.audit import service as audit
from app.modules.market import replay
from app.modules.market.models import Asset, PriceBar
from app.modules.market.providers.base import SIMULATED
from app.modules.orders import service as orders
from app.modules.portfolio.service import starting_cash
from app.modules.scenarios import game
from app.modules.scenarios.models import MarketScenario, ScenarioRun
from app.modules.scenarios.schemas import (
    Outcome,
    RunRead,
    ScenarioEdit,
    ScenarioRead,
    ScenarioWrite,
    Split,
    Week,
)
from app.modules.users.models import User

# Which stored prices stand for each asset in a historical scenario.
SYMBOLS = {"shares": replay.CALENDAR_SYMBOL, "bonds": "BOND2036", "gold": "GOLD"}
HISTORICAL_WEEKS = 8
WEEK_DAYS = 5


def find_period(shares: np.ndarray, pattern: str) -> int:
    """First day of the period in which the shares fell, or rose, the most."""
    length = HISTORICAL_WEEKS * WEEK_DAYS
    changes = shares[length:] / shares[:-length]
    return int(np.argmin(changes) if pattern == "fall" else np.argmax(changes))


def _is_invented(session: Session) -> bool:
    """True when the stored prices are the simulated ones."""
    return (
        session.scalar(
            select(PriceBar.asset_id)
            .join(Asset, Asset.id == PriceBar.asset_id)
            .where(Asset.symbol.in_(SYMBOLS.values()), PriceBar.source == SIMULATED)
            .limit(1)
        )
        is not None
    )


def _load_period(session: Session, pattern: str) -> tuple[list[Week], date, date]:
    """Weeks that ended before the replay: they say nothing about its future."""
    first = replay.first_day(session)
    if first is None:
        raise ConflictError("The market has not opened yet. Wait for the first data import.")
    closes: dict[str, dict[date, float]] = {name: {} for name in SYMBOLS}
    names = {symbol: name for name, symbol in SYMBOLS.items()}
    for symbol, day, close in session.execute(
        select(Asset.symbol, PriceBar.bar_date, PriceBar.adjusted_close)
        .join(Asset, Asset.id == PriceBar.asset_id)
        .where(Asset.symbol.in_(names), PriceBar.bar_date < first)
        .order_by(PriceBar.bar_date)
    ):
        closes[names[symbol]][day] = float(close)
    days: list[date] = []
    rows: list[list[float]] = []
    current: dict[str, float] = {}
    for day in sorted(set().union(*closes.values())):
        for name, series in closes.items():
            if day in series:
                current[name] = series[day]
        # Days without shares are holidays: the other assets keep their last price.
        if day in closes["shares"] and len(current) == len(closes):
            days.append(day)
            rows.append([current[name] for name in SYMBOLS])
    if len(rows) <= HISTORICAL_WEEKS * WEEK_DAYS:
        raise ConflictError("There is not enough price history for this scenario.")
    prices = np.array(rows)
    start = find_period(prices[:, 0], pattern)
    ends = prices[start : start + HISTORICAL_WEEKS * WEEK_DAYS + 1 : WEEK_DAYS]
    weeks = [
        Week.model_validate(dict(zip(SYMBOLS, map(float, change), strict=True)))
        for change in ends[1:] / ends[:-1] - 1
    ]
    return weeks, days[start], days[start + HISTORICAL_WEEKS * WEEK_DAYS]


def _weeks(items: Sequence[dict[str, float | str]]) -> list[Week]:
    return [Week.model_validate(item) for item in items]


def judge_run(run: ScenarioRun) -> Outcome:
    splits = [Split.model_validate(split) for split in run.splits]
    return game.judge(_weeks(run.weeks), splits, run.initial_cash, run.cost_rate)


def list_scenarios(session: Session, user: User) -> list[ScenarioRead]:
    runs: dict[int, list[ScenarioRun]] = {}
    for run in session.scalars(
        select(ScenarioRun).where(ScenarioRun.user_id == user.id).order_by(ScenarioRun.id)
    ):
        runs.setdefault(run.scenario_id, []).append(run)
    result = []
    is_invented = _is_invented(session)
    for scenario in session.scalars(
        select(MarketScenario).where(MarketScenario.is_published).order_by(MarketScenario.id)
    ):
        played = runs.get(scenario.id, [])
        outcomes = [judge_run(run) for run in played if run.finished_at]
        result.append(
            ScenarioRead.model_validate(
                {
                    "id": scenario.id,
                    "name": scenario.name,
                    "description": scenario.description,
                    "kind": scenario.kind,
                    "is_invented": scenario.kind == "simulated" or is_invented,
                    "total_weeks": len(scenario.weeks or []) or HISTORICAL_WEEKS,
                    "open_run_id": next((run.id for run in played if not run.finished_at), None),
                    "plays": len(outcomes),
                    "best_result": max((item.result for item in outcomes), default=None),
                    "passed": any(item.passed for item in outcomes),
                }
            )
        )
    return result


def start(session: Session, user: User, scenario_id: int) -> RunRead:
    """Begin a scenario, or continue the one in progress."""
    # Locking the account stops two requests from starting it twice.
    session.get(User, user.id, with_for_update={"of": User})
    scenario = session.get(MarketScenario, scenario_id)
    if scenario is None or not scenario.is_published:
        raise NotFoundError("Unknown scenario.")
    run = session.scalar(
        select(ScenarioRun).where(
            ScenarioRun.user_id == user.id,
            ScenarioRun.scenario_id == scenario.id,
            ScenarioRun.finished_at.is_(None),
        )
    )
    if run is None:
        first = last = None
        is_invented = scenario.weeks is not None or _is_invented(session)
        if scenario.weeks is not None:
            weeks = _weeks(scenario.weeks)
        else:
            weeks, first, last = _load_period(session, scenario.pattern or "fall")
        costs = orders.get_costs(session)
        run = ScenarioRun(
            scenario=scenario,
            user_id=user.id,
            # Kept with the run: a later import may replace the prices.
            weeks=[{**week.model_dump(), "is_invented": is_invented} for week in weeks],
            splits=[],
            initial_cash=float(starting_cash(session)),
            cost_rate=float(costs.commission + costs.half_spread + costs.slippage),
            first_day=first,
            last_day=last,
        )
        session.add(run)
    session.commit()
    return _to_read(run)


def _get_run(session: Session, user: User, run_id: int, lock: bool = False) -> ScenarioRun:
    query = (
        select(ScenarioRun)
        .where(ScenarioRun.id == run_id, ScenarioRun.user_id == user.id)
        .options(joinedload(ScenarioRun.scenario))
        .execution_options(populate_existing=True)
    )
    run = session.scalar(query.with_for_update(of=ScenarioRun) if lock else query)
    if run is None:
        raise NotFoundError("Unknown scenario.")
    return run


def _to_read(run: ScenarioRun) -> RunRead:
    played = len(run.splits)
    weeks = _weeks(run.weeks[:played])
    splits = [Split.model_validate(split) for split in run.splits]
    values, _ = game.play(weeks, splits, run.initial_cash, run.cost_rate)
    is_over = run.finished_at is not None
    return RunRead.model_validate(
        {
            "id": run.id,
            "scenario_id": run.scenario_id,
            "name": run.scenario.name,
            "description": run.scenario.description,
            "kind": run.scenario.kind,
            "is_invented": bool(run.weeks[0].get("is_invented", run.first_day is None)),
            "total_weeks": len(run.weeks),
            "weeks": weeks,
            "splits": splits,
            "values": [round(value, 2) for value in values],
            "cost_rate": run.cost_rate,
            "outcome": judge_run(run) if is_over else None,
            "first_day": run.first_day if is_over else None,
            "last_day": run.last_day if is_over else None,
        }
    )


def read_run(session: Session, user: User, run_id: int) -> RunRead:
    return _to_read(_get_run(session, user, run_id))


def decide(session: Session, user: User, run_id: int, week: int, split: Split) -> RunRead:
    """Choose the split for a week, then live it. `week` stops a double click."""
    run = _get_run(session, user, run_id, lock=True)
    if run.finished_at is not None or week != len(run.splits) + 1:
        raise ConflictError("This week is already played. Reload the page.")
    run.splits = [*run.splits, split.model_dump()]
    if len(run.splits) == len(run.weeks):
        run.finished_at = datetime.now(UTC)
    session.commit()
    return _to_read(_get_run(session, user, run_id))


# What an administrator does.


def list_for_edit(session: Session) -> list[ScenarioEdit]:
    return [
        ScenarioEdit.model_validate(item)
        for item in session.scalars(select(MarketScenario).order_by(MarketScenario.id))
    ]


def save(
    session: Session, admin: User, scenario_id: int | None, data: ScenarioWrite, ip: str | None
) -> ScenarioEdit:
    if scenario_id is None:
        scenario = MarketScenario(kind="simulated", created_by=admin.id)
        session.add(scenario)
    else:
        found = session.get(MarketScenario, scenario_id)
        if found is None:
            raise NotFoundError("Unknown scenario.")
        scenario = found
    if (data.weeks is not None) != (scenario.kind == "simulated"):
        raise InvalidValueError(
            "An invented scenario needs its weeks. A real period takes them from stored prices."
        )
    scenario.name, scenario.description = data.name, data.description
    scenario.is_published = data.is_published
    if data.weeks is not None:
        scenario.weeks = [week.model_dump() for week in data.weeks]
    session.flush()
    audit.record(
        session,
        "scenario.created" if scenario_id is None else "scenario.changed",
        "market_scenario",
        user_id=admin.id,
        entity_id=scenario.id,
        after={"name": scenario.name, "is_published": scenario.is_published},
        ip=ip,
    )
    session.commit()
    return ScenarioEdit.model_validate(scenario)
