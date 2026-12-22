"""Simulations saved by the users, in one list."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.core.errors import ConflictError, NotFoundError
from app.modules.actuarial.models import InsuranceProduct, InsuranceQuote
from app.modules.admin.schemas import Detail, Kind, ResultPage, ResultRead
from app.modules.audit import service as audit
from app.modules.backtests.models import Backtest
from app.modules.portfolio.models import Portfolio
from app.modules.recommendations.models import Recommendation
from app.modules.scenarios import service as scenarios
from app.modules.scenarios.models import ScenarioRun
from app.modules.stress.models import StressTest
from app.modules.users.models import User

# From the strongest to the weakest.
RESILIENCE = ("solid", "fragile", "below_minimum")

Content = tuple[str, str, list[Detail]]


def _percent(value: float) -> str:
    return f"{value:+.1%}"


def _name(code: str) -> str:
    return code.replace("_", " ").capitalize()


def _strategy(item: Backtest) -> Content:
    ranked = sorted(item.results, key=lambda result: -result.metrics["total_return"])
    details = [
        Detail(label=_name(result.strategy_type), value=_percent(result.metrics["total_return"]))
        for result in ranked
    ]
    best = f"Best: {details[0].label}, {details[0].value}" if details else "No strategy"
    title = f"{item.asset.symbol}, {item.start_date:%d %b %Y} to {item.end_date:%d %b %Y}"
    return title, best, details


def _stress(item: StressTest) -> Content:
    details = [
        Detail(
            label=f"{run.financials.bank.name}, {run.scenario_name}",
            value=_name(run.resilience_level),
        )
        for run in item.runs
    ]
    banks = {run.financials.bank.name for run in item.runs}
    names = {run.scenario_name for run in item.runs}
    worst = max((run.resilience_level for run in item.runs), key=RESILIENCE.index)
    return (
        ", ".join(sorted(names)),
        f"{len(banks)} banks. Weakest result: {worst.replace('_', ' ')}",
        details,
    )


def _quote(item: InsuranceQuote) -> Content:
    details = [Detail(label=_name(name), value=str(value)) for name, value in item.profile.items()]
    return item.product.name, f"Premium: {item.premium:,.2f}", details


def _scenario(item: ScenarioRun) -> Content:
    outcome = scenarios.judge_run(item)
    details = [
        Detail(label="Everything in shares", value=_percent(outcome.shares_only)),
        Detail(label="Equal parts", value=_percent(outcome.equal_parts)),
        Detail(label="Largest fall", value=f"{outcome.largest_fall:.1%}"),
    ]
    success = "succeeded" if outcome.passed else "not succeeded"
    return item.scenario.name, f"{_percent(outcome.result)}, {success}", details


def _recommendation(item: Recommendation) -> Content:
    details = [
        Detail(label=line["symbol"], value=f"{line['current']:.1%} to {line['target']:.1%}")
        for line in item.lines
    ]
    return f"{_name(item.profile)} profile", _name(item.status), details


@dataclass(frozen=True)
class Source:
    model: type[Any]
    # From the saved row to its owner.
    owned: Callable[[Any], Any]
    created_at: InstrumentedAttribute[Any]
    describe: Callable[[Any], Content]
    condition: ColumnElement[bool] | None = None
    can_delete: bool = True


SOURCES: dict[Kind, Source] = {
    "strategy": Source(
        Backtest,
        lambda query: query.join(User, User.id == Backtest.user_id),
        Backtest.created_at,
        _strategy,
    ),
    "stress": Source(
        StressTest,
        lambda query: query.join(User, User.id == StressTest.user_id),
        StressTest.created_at,
        _stress,
    ),
    "quote": Source(
        InsuranceQuote,
        lambda query: query.join(
            InsuranceProduct, InsuranceProduct.id == InsuranceQuote.product_id
        ).join(User, User.id == InsuranceProduct.user_id),
        InsuranceQuote.created_at,
        _quote,
    ),
    "scenario": Source(
        ScenarioRun,
        lambda query: query.join(User, User.id == ScenarioRun.user_id),
        ScenarioRun.created_at,
        _scenario,
        condition=ScenarioRun.finished_at.is_not(None),
    ),
    # Its orders refer to it in the history of the portfolio, so it stays.
    "recommendation": Source(
        Recommendation,
        lambda query: query.join(Portfolio, Portfolio.id == Recommendation.portfolio_id).join(
            User, User.id == Portfolio.user_id
        ),
        Recommendation.created_at,
        _recommendation,
        can_delete=False,
    ),
}


def _filtered(source: Source, query: Any, username: str) -> Any:
    query = source.owned(query.select_from(source.model))
    if source.condition is not None:
        query = query.where(source.condition)
    if username:
        query = query.where(User.username.icontains(username, autoescape=True))
    return query


def list_results(
    session: Session, kind: Kind | None, username: str, offset: int, limit: int
) -> ResultPage:
    kinds: Sequence[Kind] = [kind] if kind else list(SOURCES)
    total = 0
    found: list[tuple[Kind, Any, str]] = []
    for name in kinds:
        source = SOURCES[name]
        total += session.scalar(_filtered(source, select(func.count()), username)) or 0
        # The page may come from one kind only, so each gives everything up to its end.
        rows = session.execute(
            _filtered(source, select(source.model, User.username), username)
            .order_by(source.created_at.desc(), source.model.id.desc())
            .limit(offset + limit)
        ).unique()
        found += [(name, item, owner) for item, owner in rows]
    found.sort(key=lambda row: (row[1].created_at, row[0], row[1].id), reverse=True)
    items = []
    for name, item, owner in found[offset : offset + limit]:
        title, summary, details = SOURCES[name].describe(item)
        items.append(
            ResultRead(
                kind=name,
                id=item.id,
                username=owner,
                created_at=item.created_at,
                title=title,
                summary=summary,
                details=details,
            )
        )
    return ResultPage(total=total, items=items)


def delete_result(
    session: Session, actor: User, kind: Kind, result_id: int, ip: str | None
) -> None:
    source = SOURCES[kind]
    if not source.can_delete:
        raise ConflictError("A recommendation belongs to the history of a portfolio.")
    row = session.execute(
        _filtered(source, select(source.model, User.username), "").where(
            source.model.id == result_id
        )
    ).first()
    if row is None:
        raise NotFoundError("Unknown result.")
    item, owner = row
    title, summary, _ = source.describe(item)
    audit.record(
        session,
        "result.deleted",
        kind,
        user_id=actor.id,
        entity_id=item.id,
        before={"owner": owner, "title": title, "summary": summary},
        ip=ip,
    )
    session.delete(item)
    session.commit()
