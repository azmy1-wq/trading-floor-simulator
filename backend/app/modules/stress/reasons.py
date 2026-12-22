"""Why a bank reacts as it does, and why two banks react differently."""

from collections.abc import Sequence
from dataclasses import fields, replace

from app.modules.explanations import shapley
from app.modules.stress import engine, shocks
from app.modules.stress.bank import Assumptions, Bank, BorrowerModel
from app.modules.stress.engine import Indicators
from app.modules.stress.shocks import FACTORS, Shocks

# Characteristics that are exchanged together between two banks.
GROUPS: dict[str, tuple[str, ...]] = {
    "capital": ("equity", "tier1_capital", "total_capital", "risk_weighted_assets"),
    "bad_loans": ("gross_financing", "npl_ratio", "provisions", "cost_of_risk"),
    "profitability": ("operating_income", "operating_costs", "net_income", "tax_share"),
    "holdings": ("liquid_assets", "fixed_income", "equities", "duration"),
    # The business model, in three parts: their effects are often opposite.
    "rate_link": ("deposits", "floating_share", "deposit_sensitivity"),
    "risk_sharing": (
        "investment_accounts",
        "distributed_profit",
        "profit_reserve",
        "risk_reserve",
    ),
    "partnerships": ("partnerships",),
}
NOT_AMOUNTS = {
    "category",
    "npl_ratio",
    "duration",
    "tax_share",
    "floating_share",
    "deposit_sensitivity",
}
AMOUNTS = [item.name for item in fields(Bank) if item.name not in NOT_AMOUNTS]


def split_by_shock(
    bank: Bank, scenario: Shocks, model: BorrowerModel, assumptions: Assumptions
) -> dict[str, Indicators]:
    """Share of each shock in the change of every indicator after three years."""
    moving = [factor for factor in FACTORS if any(scenario.get(factor, []))]
    names: list[str] = []

    def outcome(active: tuple[bool, ...]) -> list[float]:
        on = {factor for factor, chosen in zip(moving, active, strict=True) if chosen}
        path = shocks.years(scenario, tuple(factor in on for factor in FACTORS))
        last = engine.project(bank, path, model, assumptions).years[-1]
        names[:] = last
        return list(last.values())

    shares = shapley.split(len(moving), outcome)
    return {
        factor: dict(zip(names, map(float, line), strict=True))
        for factor, line in zip(moving, shares, strict=True)
    }


def same_size(bank: Bank) -> Bank:
    """The same bank with total assets of 100, to compare banks of different sizes."""
    return replace(
        bank, **{name: getattr(bank, name) * 100 / bank.total_assets for name in AMOUNTS}
    )


def average(banks: Sequence[Bank]) -> Bank:
    """The typical bank of a category."""
    resized = [same_size(bank) for bank in banks]
    means = {
        item.name: sum(getattr(bank, item.name) for bank in resized) / len(resized)
        for item in fields(Bank)
        if item.name != "category"
    }
    return Bank(category=banks[0].category, **means)


def capital_impact(
    bank: Bank, scenario: Shocks, model: BorrowerModel, assumptions: Assumptions
) -> float:
    """Change of the capital ratio after three years, against a path without shocks."""
    with_shocks, without = (
        engine.project(bank, shocks.years(scenario, scale=scale), model, assumptions).years[-1]
        for scale in (1, 0)
    )
    return with_shocks["capital_ratio"] - without["capital_ratio"]


def split_by_characteristic(
    first: Bank, second: Bank, scenario: Shocks, model: BorrowerModel, assumptions: Assumptions
) -> dict[str, float]:
    """What makes the impact on `first` differ from the impact on `second`."""
    # One set of rules for every mixed bank. It includes those of the conventional category.
    first, second = (
        replace(same_size(bank), category="non_conventional") for bank in (first, second)
    )

    def outcome(taken: tuple[bool, ...]) -> list[float]:
        values = {
            name: getattr(first, name)
            for group, chosen in zip(GROUPS.values(), taken, strict=True)
            if chosen
            for name in group
        }
        return [capital_impact(replace(second, **values), scenario, model, assumptions)]

    shares = shapley.split(len(GROUPS), outcome)
    return {group: float(line[0]) for group, line in zip(GROUPS, shares, strict=True)}
