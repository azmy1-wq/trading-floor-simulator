from collections.abc import Sequence
from dataclasses import asdict, fields
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ForbiddenError, InvalidValueError, NotFoundError
from app.core.permissions import Permission
from app.modules.audit import service as audit
from app.modules.explanations.models import SHAPLEY, Explanation
from app.modules.ml import registry
from app.modules.ml.models import ModelVersion
from app.modules.parameters.service import get_decimal
from app.modules.stress import engine, reasons, reverse, shocks
from app.modules.stress.bank import Assumptions, Bank, BorrowerModel
from app.modules.stress.models import (
    BankFinancials,
    BankRecord,
    StressRun,
    StressScenario,
    StressTest,
)
from app.modules.stress.schemas import (
    AssumptionsRead,
    BankRead,
    Contribution,
    Difference,
    GeneratedShocks,
    GroupEffect,
    Losses,
    ModelSummary,
    Overview,
    RunRead,
    ScenarioRead,
    ScenarioWrite,
    Severity,
    TestRead,
    TestRequest,
    TestSummary,
)
from app.modules.users.models import User

MAX_TESTS = 50
MAX_SCENARIOS = 50
AVERAGES = {
    "conventional": "Average conventional bank",
    "non_conventional": "Average non-conventional bank",
}


# --- Reading the inputs


def read_assumptions(session: Session) -> Assumptions:
    return Assumptions(
        **{
            item.name: float(get_decimal(session, f"stress.{item.name}"))
            for item in fields(Assumptions)
        }
    )


def to_bank(record: BankFinancials) -> Bank:
    values: dict[str, Any] = {
        item.name: float(getattr(record, item.name))
        for item in fields(Bank)
        if item.name not in ("category", "tax_share", "partnerships")
    }
    usual = values["operating_income"] - values["operating_costs"] - values["cost_of_risk"]
    return Bank(
        category="conventional" if record.bank.category == "conventional" else "non_conventional",
        # Chosen so that a year without shocks gives back the published result.
        tax_share=1 - values["net_income"] / usual if usual > 0 else 0.0,
        partnerships=values["gross_financing"] * record.financing_mix.get("partnership", 0),
        **values,
    )


def to_model(version: ModelVersion) -> BorrowerModel:
    return BorrowerModel(**version.settings["weights"], persistence=version.settings["persistence"])


def _summarise_model(version: ModelVersion) -> ModelSummary:
    scores = version.metrics["scores"]
    return ModelSummary(
        version=version.version,
        countries=version.metrics["countries"],
        is_synthetic=version.dataset is not None and version.dataset.is_synthetic,
        is_useful=scores["linear"]["error"] < scores["no_change"]["error"],
        error=scores["linear"]["error"],
    )


def _bank_read(record: BankFinancials) -> BankRead:
    return BankRead(
        id=record.id,
        name=record.bank.name,
        category=to_bank(record).category,
        is_synthetic=record.bank.is_synthetic,
        data_source=record.bank.data_source,
        fiscal_year=record.fiscal_year,
        currency=record.currency,
        figures={
            name: float(value)
            for name, value in asdict(to_bank(record)).items()
            if name != "category"
        },
        financing_mix=record.financing_mix,
        estimated=record.estimated,
    )


def _latest_accounts(session: Session) -> Sequence[BankFinancials]:
    latest = (
        select(BankFinancials.bank_id, func.max(BankFinancials.fiscal_year).label("year"))
        .group_by(BankFinancials.bank_id)
        .subquery()
    )
    return session.scalars(
        select(BankFinancials)
        .join(
            latest,
            (BankFinancials.bank_id == latest.c.bank_id)
            & (BankFinancials.fiscal_year == latest.c.year),
        )
        .join(BankRecord, BankRecord.id == BankFinancials.bank_id)
        .order_by(BankRecord.is_synthetic, BankRecord.category, BankRecord.id)
    ).all()


def read_overview(session: Session, user: User) -> Overview:
    version = registry.active_version(session, registry.BAD_LOANS)
    return Overview(
        banks=[_bank_read(record) for record in _latest_accounts(session)],
        scenarios=[_scenario_read(scenario) for scenario in _visible_scenarios(session, user)],
        assumptions=AssumptionsRead.model_validate(read_assumptions(session)),
        model=_summarise_model(version) if version else None,
    )


# --- Scenarios


def _in_order(sizes: dict[str, list[float]]) -> shocks.Shocks:
    """The database does not keep the order of the factors."""
    return {factor: sizes[factor] for factor in shocks.FACTORS if factor in sizes}


def _scenario_read(scenario: StressScenario) -> ScenarioRead:
    return ScenarioRead.model_validate(
        {
            "id": scenario.id,
            "name": scenario.name,
            "description": scenario.description,
            "origin": scenario.origin,
            "is_public": scenario.user_id is None,
            "shocks": _in_order(scenario.shocks),
        }
    )


def _visible_scenarios(session: Session, user: User) -> Sequence[StressScenario]:
    return session.scalars(
        select(StressScenario)
        .where(or_(StressScenario.user_id.is_(None), StressScenario.user_id == user.id))
        .order_by(StressScenario.user_id.is_not(None), StressScenario.id)
    ).all()


def _check_public(user: User) -> None:
    if Permission.STRESS_MANAGE not in user.permission_codes:
        raise ForbiddenError("Only an administrator can change a shared scenario.")


def _get_scenario(session: Session, user: User, scenario_id: int) -> StressScenario:
    """A scenario that the user may change."""
    scenario = session.get(StressScenario, scenario_id)
    if scenario is None or scenario.user_id not in (None, user.id):
        raise NotFoundError("Unknown scenario.")
    if scenario.user_id is None:
        _check_public(user)
    return scenario


def _record(
    session: Session,
    user: User,
    action: str,
    scenario: StressScenario,
    ip: str | None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> None:
    audit.record(
        session,
        f"scenario.{action}",
        "stress_scenario",
        user_id=user.id,
        entity_id=scenario.id,
        before=before,
        after=after,
        ip=ip,
    )


def _content(scenario: StressScenario) -> dict[str, Any]:
    return {"name": scenario.name, "shocks": scenario.shocks}


def _check_name(session: Session, owner: int | None, name: str, but: int | None = None) -> None:
    """Results are read by scenario name, so a user must not see the same one twice."""
    same = select(StressScenario.id).where(
        func.lower(StressScenario.name) == name.lower(), StressScenario.id != (but or 0)
    )
    if owner is not None:
        same = same.where(or_(StressScenario.user_id.is_(None), StressScenario.user_id == owner))
    else:
        same = same.where(StressScenario.user_id.is_(None))
    if session.scalar(same.limit(1)) is not None:
        raise ConflictError("A scenario with this name already exists.")


def create_scenario(
    session: Session, user: User, data: ScenarioWrite, ip: str | None
) -> ScenarioRead:
    owner = None if data.is_public else user.id
    if owner is None:
        _check_public(user)
    count = session.scalar(
        select(func.count()).select_from(StressScenario).where(StressScenario.user_id == user.id)
    )
    if owner is not None and (count or 0) >= MAX_SCENARIOS:
        raise ConflictError(f"You have {MAX_SCENARIOS} scenarios. Delete one first.")
    _check_name(session, owner, data.name)
    scenario = StressScenario(
        name=data.name,
        description=data.description,
        origin=data.origin,
        user_id=owner,
        shocks={str(factor): sizes for factor, sizes in data.shocks.items()},
    )
    session.add(scenario)
    session.flush()
    if owner is None:
        _record(session, user, "created", scenario, ip, after=_content(scenario))
    session.commit()
    return _scenario_read(scenario)


def update_scenario(
    session: Session, user: User, scenario_id: int, data: ScenarioWrite, ip: str | None
) -> ScenarioRead:
    """Its owner does not change. Past tests keep the version they used."""
    scenario = _get_scenario(session, user, scenario_id)
    _check_name(session, scenario.user_id, data.name, but=scenario.id)
    before = _content(scenario)
    scenario.name, scenario.description = data.name, data.description
    scenario.shocks = {str(factor): sizes for factor, sizes in data.shocks.items()}
    if scenario.user_id is None:
        _record(session, user, "updated", scenario, ip, before=before, after=_content(scenario))
    session.commit()
    return _scenario_read(scenario)


def delete_scenario(session: Session, user: User, scenario_id: int, ip: str | None) -> None:
    scenario = _get_scenario(session, user, scenario_id)
    if scenario.user_id is None:
        _record(session, user, "deleted", scenario, ip, before=_content(scenario))
    session.delete(scenario)
    session.commit()


def _active_model(session: Session) -> ModelVersion:
    version = registry.active_version(session, registry.BAD_LOANS)
    if version is None:
        raise ConflictError(
            "The model of bad loans is not ready. It is trained after the first data import."
        )
    return version


def generate_shocks(session: Session, severity: Severity) -> GeneratedShocks:
    """The economy of past crises: the shock, then a slow return to normal."""
    version = _active_model(session)
    crisis = version.metrics["crises"][severity]
    points = {name: round(100 * crisis[name], 1) for name in ("gdp", "unemployment")}
    rate = round(100 * crisis["interest_rate"], 1)
    sizes: shocks.Shocks = {
        "gdp": [points["gdp"], round(points["gdp"] / 2, 1), 0],
        "unemployment": [points["unemployment"]] * 2 + [round(points["unemployment"] / 2, 1)],
        "interest_rate": [rate, rate, round(rate / 2, 1)],
    }
    return GeneratedShocks(
        severity=severity,
        cases=crisis["cases"],
        npl_rise=crisis["npl_rise"],
        is_synthetic=_summarise_model(version).is_synthetic,
        shocks={
            factor: [min(size, shocks.LIMITS[factor]) for size in values]
            for factor, values in sizes.items()
            if any(values)
        },
    )


# --- Tests


def run_test(session: Session, user: User, data: TestRequest) -> TestRead:
    version = _active_model(session)
    saved = session.scalar(
        select(func.count()).select_from(StressTest).where(StressTest.user_id == user.id)
    )
    if (saved or 0) >= MAX_TESTS:
        raise ConflictError(f"You have {MAX_TESTS} saved tests. Delete one first.")
    banks = [record for record in _latest_accounts(session) if record.id in data.bank_ids]
    scenarios = [
        scenario
        for scenario in _visible_scenarios(session, user)
        if scenario.id in data.scenario_ids
    ]
    if len(banks) < len(set(data.bank_ids)) or len(scenarios) < len(set(data.scenario_ids)):
        raise InvalidValueError("A bank or a scenario is unknown. Reload the page.")
    if len({scenario.name for scenario in scenarios}) < len(scenarios):
        raise InvalidValueError("Two scenarios have the same name. Rename yours first.")

    model, assumptions = to_model(version), read_assumptions(session)
    test = StressTest(user_id=user.id, model_version=version, assumptions=asdict(assumptions))
    explained = []
    for scenario in scenarios:
        sizes = _in_order(scenario.shocks)
        for record in banks:
            bank = to_bank(record)
            stressed = engine.project(bank, shocks.years(sizes), model, assumptions)
            run = StressRun(
                financials=record,
                scenario_name=scenario.name,
                shocks={**sizes},
                resilience_level=engine.level(stressed.years, assumptions),
                baseline=engine.project(
                    bank, shocks.years(sizes, scale=0), model, assumptions
                ).years,
                stressed=stressed.years,
                losses=stressed.losses,
                breaking_point=reverse.breaking_point(bank, sizes, model, assumptions),
            )
            test.runs.append(run)
            explained.append((run, reasons.split_by_shock(bank, sizes, model, assumptions)))
    session.add(test)
    session.flush()
    for run, parts in explained:
        session.add(
            Explanation(
                stress_run_id=run.id,
                method=SHAPLEY,
                contributions=[
                    {"factor": factor, "effects": effects} for factor, effects in parts.items()
                ],
            )
        )
    session.commit()
    return _to_read(session, test)


def _get_test(session: Session, user: User, test_id: int) -> StressTest:
    test = session.scalar(
        select(StressTest).where(StressTest.id == test_id, StressTest.user_id == user.id)
    )
    if test is None:
        raise NotFoundError("Unknown test.")
    return test


def _unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def _to_summary(test: StressTest) -> TestSummary:
    return TestSummary(
        id=test.id,
        created_at=test.created_at,
        banks=_unique([run.financials.bank.name for run in test.runs]),
        scenarios=_unique([run.scenario_name for run in test.runs]),
    )


def _to_read(session: Session, test: StressTest) -> TestRead:
    parts = {
        item.stress_run_id: item.contributions
        for item in session.scalars(
            select(Explanation).where(Explanation.stress_run_id.in_([run.id for run in test.runs]))
        )
    }
    banks = {run.financials.id: run.financials for run in test.runs}
    return TestRead(
        **_to_summary(test).model_dump(),
        assumptions=AssumptionsRead(**test.assumptions),
        model=_summarise_model(test.model_version),
        bank_details=[_bank_read(record) for record in banks.values()],
        shocks={run.scenario_name: _in_order(run.shocks) for run in test.runs},
        runs=[
            RunRead(
                id=run.id,
                bank_id=run.financials.id,
                scenario=run.scenario_name,
                resilience_level=run.resilience_level,
                baseline=run.baseline,
                stressed=run.stressed,
                losses=Losses(**run.losses),
                breaking_point=run.breaking_point,
                contributions=[Contribution(**item) for item in parts.get(run.id, [])],
            )
            for run in test.runs
        ],
    )


def read_test(session: Session, user: User, test_id: int) -> TestRead:
    return _to_read(session, _get_test(session, user, test_id))


def list_tests(session: Session, user: User) -> Sequence[TestSummary]:
    rows = session.scalars(
        select(StressTest).where(StressTest.user_id == user.id).order_by(StressTest.id.desc())
    )
    return [_to_summary(row) for row in rows]


def delete_test(session: Session, user: User, test_id: int) -> None:
    session.delete(_get_test(session, user, test_id))
    session.commit()


def explain_difference(
    session: Session, user: User, test_id: int, scenario: str, first: str, second: str
) -> Difference:
    """Why the first bank reacts differently. A bank is a number, or a category for its average."""
    test = _get_test(session, user, test_id)
    runs = [run for run in test.runs if run.scenario_name == scenario]
    if not runs:
        raise NotFoundError("Unknown scenario.")

    def find(key: str) -> tuple[str, Bank]:
        if key in AVERAGES:
            members = [to_bank(r.financials) for r in runs if r.financials.bank.category == key]
            if members:
                return AVERAGES[key], reasons.average(members)
        for run in runs:
            if str(run.financials.id) == key:
                return run.financials.bank.name, to_bank(run.financials)
        raise NotFoundError("This bank is not in the test.")

    (first_name, first_bank), (second_name, second_bank) = find(first), find(second)
    setting = (
        _in_order(runs[0].shocks),
        to_model(test.model_version),
        Assumptions(**test.assumptions),
    )
    effects = reasons.split_by_characteristic(first_bank, second_bank, *setting)
    return Difference(
        first=first_name,
        second=second_name,
        scenario=scenario,
        first_impact=reasons.capital_impact(first_bank, *setting),
        second_impact=reasons.capital_impact(second_bank, *setting),
        effects=[
            GroupEffect.model_validate({"group": group, "effect": effect})
            for group, effect in effects.items()
        ],
    )
