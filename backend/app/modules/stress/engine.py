"""Three years in the life of a bank, with or without shocks.

The balance sheet does not grow. Without shocks, each year repeats the last known
one: same income, same costs, same bad loans. Shocks add losses, which reduce the
result, then the capital. What differs between the two categories of banks is in
`conventional.py` and `non_conventional.py`.

Amounts are in millions. This is a statistical estimate, so it uses floating point.
"""

import math
from dataclasses import dataclass
from typing import Literal

from app.modules.stress import conventional, non_conventional
from app.modules.stress.bank import Assumptions, Bank, BorrowerModel, Stress
from app.modules.stress.shocks import Year

Level = Literal["solid", "fragile", "below_minimum"]
# Points of capital ratio above the minimum under which a bank is called fragile.
COMFORT = 0.025

Indicators = dict[str, float]


@dataclass
class Projection:
    # Today, then one item per year.
    years: list[Indicators]
    # Total of the three years, before tax, against a path without shocks.
    losses: dict[str, float]


def _logit(share: float) -> float:
    share = min(max(share, 1e-4), 1 - 1e-4)
    return math.log(share / (1 - share))


def _logistic(value: float) -> float:
    return 1 / (1 + math.exp(-value))


def _measure(
    bank: Bank,
    assumptions: Assumptions,
    *,
    capital_change: float,
    net_income: float,
    npl_ratio: float,
    provisions: float,
    liquid: float,
    lost: float,
) -> Indicators:
    total = bank.total_capital + capital_change
    bad_loans = npl_ratio * bank.gross_financing
    values = {
        "capital_ratio": total / bank.risk_weighted_assets,
        "tier1_ratio": (bank.tier1_capital + capital_change) / bank.risk_weighted_assets,
        "npl_ratio": npl_ratio,
        "coverage": provisions / bad_loans if bad_loans else 0.0,
        "roa": net_income / bank.total_assets,
        "roe": net_income / bank.equity,
        "liquidity": liquid / bank.deposits,
        "loss_share": lost / bank.total_capital,
    }
    if bank.category == "non_conventional":
        values["shared_capital_ratio"] = total / non_conventional.shared_assets(bank, assumptions)
    return values


def project(
    bank: Bank, path: list[Year], model: BorrowerModel, assumptions: Assumptions
) -> Projection:
    rules = conventional if bank.category == "conventional" else non_conventional
    usual_defaults = bank.cost_of_risk / assumptions.loss_given_default
    usual_profit = bank.operating_income - bank.operating_costs - bank.cost_of_risk

    pressure = 0.0
    npl_ratio = bank.npl_ratio
    macro_ratio = _logistic(_logit(npl_ratio))
    other_defaults = 0.0
    loss_rate = assumptions.loss_given_default
    bonds, shares = bank.fixed_income, bank.equities
    provisions = bank.provisions
    reserves = rules.reserves(bank)
    capital_change = 0.0
    losses = dict.fromkeys(("credit", "market", "margin", "income", "depositors"), 0.0)

    def measure(net_income: float) -> Indicators:
        return _measure(
            bank,
            assumptions,
            capital_change=capital_change,
            net_income=net_income,
            npl_ratio=npl_ratio,
            provisions=provisions,
            liquid=bank.liquid_assets + bonds + shares,
            lost=sum(size for cause, size in losses.items() if cause != "depositors"),
        )

    years = [measure(bank.net_income)]
    before = Year()
    for now in path:
        # Bad loans: what the economy adds (statistical model), then the direct shock.
        pressure = model.persistence * pressure + (
            model.gdp * now.gdp
            + model.unemployment * (now.unemployment - before.unemployment)
            # Borrowers with a fixed price do not feel a rise in rates.
            + model.interest_rate * bank.floating_share * (now.interest_rate - before.interest_rate)
        )
        new_macro_ratio = _logistic(_logit(bank.npl_ratio) + pressure)
        added = usual_defaults * now.default_rate
        new_bad = (new_macro_ratio - macro_ratio) * bank.gross_financing + added
        macro_ratio, other_defaults = new_macro_ratio, other_defaults + added

        # Weaker guarantees cost more on new bad loans and on those already there.
        new_loss_rate = 1 - (1 - assumptions.loss_given_default) * (1 - now.asset_quality)
        credit = (
            new_loss_rate * max(0.0, usual_defaults + new_bad)
            + (new_loss_rate - loss_rate) * npl_ratio * bank.gross_financing
        )
        # Provisions are never released: a prudent choice.
        extra_credit = max(0.0, credit - bank.cost_of_risk)
        loss_rate = new_loss_rate
        npl_ratio = min(macro_ratio + other_defaults / bank.gross_financing, 1.0)
        provisions += extra_credit

        # Bonds lose value when rates rise. Shares follow the market.
        new_bonds = bank.fixed_income * max(0.0, 1 - bank.duration * now.interest_rate)
        new_shares = shares * (1 - now.equity_market)
        market = bonds - new_bonds + shares - new_shares
        bonds, shares = new_bonds, new_shares

        stress = Stress(
            rate_rise=now.interest_rate, share_fall=now.equity_market, credit=extra_credit
        )
        borne = rules.share_losses(bank, stress, assumptions, reserves)
        income = bank.operating_income * now.income

        profit = usual_profit - borne.credit - market - borne.margin - income
        net_income = profit * (1 - bank.tax_share) if profit > 0 else profit
        capital_change += net_income - assumptions.payout * max(net_income, 0.0)
        for cause, size in (
            ("credit", borne.credit),
            ("market", market),
            ("margin", borne.margin),
            ("income", income),
            ("depositors", borne.depositors),
        ):
            losses[cause] += size
        years.append(measure(net_income))
        before = now
    return Projection(years, losses)


def room(years: list[Indicators], assumptions: Assumptions) -> float:
    """Smallest distance between a capital ratio and its minimum, after today."""
    return min(
        min(
            year["capital_ratio"] - assumptions.capital_minimum,
            year["tier1_ratio"] - assumptions.tier1_minimum,
        )
        for year in years[1:]
    )


def level(years: list[Indicators], assumptions: Assumptions) -> Level:
    left = room(years, assumptions)
    if left < 0:
        return "below_minimum"
    return "fragile" if left < COMFORT else "solid"
