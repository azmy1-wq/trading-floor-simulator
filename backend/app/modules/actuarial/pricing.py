"""How often claims happen, what they cost, and the price that follows.

Two generalised linear models with a log link, the reference method in motor insurance:
Poisson for the number of claims, Gamma for their cost. Each class of a variable
multiplies the result by its own factor, so a price can be read line by line.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.modules.actuarial.risk_data import VARIABLES, Cells, Floats, Indexes

# Number of groups, from the lowest expected risk to the highest, used to judge a model.
RISK_GROUPS = 5
STEPS = 100


def fit(design: Floats, average: Floats, weight: Floats, power: int) -> Floats:
    """Weights of a model with a log link. Variance of the average: mean ** power / weight.

    Power 1 is a Poisson model, power 2 a Gamma model. Method: iterated least squares.
    """
    weights = np.zeros(design.shape[1])
    weights[0] = np.log(np.average(average, weights=weight))
    # Keeps a class with almost no data from moving away without limit.
    penalty = np.full(design.shape[1], 1e-6 * weight.sum())
    penalty[0] = 0
    for _ in range(STEPS):
        linear = design @ weights
        mean = np.exp(linear)
        force = weight * mean ** (2 - power)
        target = linear + (average - mean) / mean
        weighted = design * force[:, None]
        new = np.linalg.solve(weighted.T @ design + np.diag(penalty), weighted.T @ target)
        moved = float(np.max(np.abs(new - weights)))
        weights = np.asarray(new, dtype=np.float64)
        if moved < 1e-10:
            break
    return weights


def _deviance(claims: Floats, expected: Floats) -> float:
    """Distance between observed and expected numbers of claims, for a Poisson model."""
    ratio = np.where(claims > 0, claims / expected, 1.0)
    return float(2 * np.sum(claims * np.log(ratio) - claims + expected))


@dataclass
class Tariff:
    """A trained model. `factors[variable][class]` multiplies the base."""

    base_frequency: float
    base_severity: float
    frequency_factors: dict[str, list[float]]
    severity_factors: dict[str, list[float]]

    def _apply(
        self, base: float, factors: dict[str, list[float]], classes: dict[str, Indexes]
    ) -> Floats:
        result = np.full(len(next(iter(classes.values()))), base)
        for name, values in factors.items():
            result = result * np.array(values)[classes[name]]
        return result

    def frequency(self, classes: dict[str, Indexes]) -> Floats:
        """Claims per year."""
        return self._apply(self.base_frequency, self.frequency_factors, classes)

    def severity(self, classes: dict[str, Indexes]) -> Floats:
        """Average cost of a claim."""
        return self._apply(self.base_severity, self.severity_factors, classes)


def _fit_factors(
    cells: Cells, variables: Sequence[str], average: Floats, weight: Floats, power: int
) -> tuple[float, dict[str, list[float]]]:
    columns = [np.ones(len(average))]
    places: list[tuple[str, int]] = []
    for name in variables:
        # The most common class is the reference: its factor is 1.
        sizes = np.bincount(
            cells.classes[name], weights=weight, minlength=len(VARIABLES[name].classes)
        )
        for index in range(len(sizes)):
            if index != int(np.argmax(sizes)):
                columns.append((cells.classes[name] == index).astype(np.float64))
                places.append((name, index))
    weights = fit(np.column_stack(columns), average, weight, power)
    factors = {name: [1.0] * len(VARIABLES[name].classes) for name in variables}
    for (name, index), value in zip(places, weights[1:], strict=True):
        factors[name][index] = float(np.exp(value))
    return float(np.exp(weights[0])), factors


def learn(cells: Cells, variables: Sequence[str]) -> Tariff:
    """Learn from the training part only."""
    known = cells.select(~cells.is_test)
    frequency = _fit_factors(
        known, variables, known.claims / known.exposure, known.exposure, power=1
    )
    paid = known.select(known.claims > 0)
    severity = _fit_factors(paid, variables, paid.capped_amount / paid.claims, paid.claims, power=2)
    tariff = Tariff(frequency[0], severity[0], frequency[1], severity[1])
    # Very large claims are shared between all the contracts, and the total is respected.
    expected = known.exposure * tariff.frequency(known.classes) * tariff.severity(known.classes)
    tariff.base_severity *= float(known.amount.sum() / expected.sum())
    return tariff


def judge(cells: Cells, tariff: Tariff) -> dict[str, Any]:
    """Compare what the model expects with what happened, on contracts it did not see."""
    known, unseen = cells.select(~cells.is_test), cells.select(cells.is_test)
    expected = unseen.exposure * tariff.frequency(unseen.classes)
    cost = expected * tariff.severity(unseen.classes)
    same_for_all = unseen.exposure * float(known.claims.sum() / known.exposure.sum())
    order = np.argsort(tariff.frequency(unseen.classes), kind="stable")
    seen = np.cumsum(unseen.exposure[order])
    # Groups of about the same number of years insured.
    group = np.minimum((RISK_GROUPS * (seen - seen[0]) / seen[-1]).astype(int), RISK_GROUPS - 1)
    groups = []
    for number in range(RISK_GROUPS):
        members = order[group == number]
        if len(members) == 0:
            continue
        years = float(unseen.exposure[members].sum())
        groups.append(
            {
                "expected": float(expected[members].sum()) / years,
                "observed": float(unseen.claims[members].sum()) / years,
            }
        )
    constant = _deviance(unseen.claims, same_for_all)
    return {
        "contracts": int(unseen.contracts.sum()),
        "expected_claims": float(expected.sum()),
        "observed_claims": float(unseen.claims.sum()),
        "expected_cost": float(cost.sum()),
        "observed_cost": float(unseen.amount.sum()),
        # Share of the differences between groups of similar drivers that the variables explain.
        "explained": 1 - _deviance(unseen.claims, expected) / constant if constant else 0.0,
        "groups": groups,
    }


@dataclass(frozen=True)
class Terms:
    """What the contract promises and what the insurer adds to the price."""

    months: int
    # Left to the client on each claim.
    deductible: float
    # Largest payment for a claim. None: no limit.
    limit: float | None
    # Added to the expected claims, for bad surprises.
    safety: float
    # Shares of the price.
    expenses: float
    profit: float


def payments(amounts: Floats, terms: Terms) -> Floats:
    """What the insurer pays for claims of these amounts."""
    limited = amounts if terms.limit is None else np.minimum(amounts, terms.limit)
    return np.asarray(np.maximum(limited - terms.deductible, 0.0), dtype=np.float64)


@dataclass(frozen=True)
class Price:
    yearly_frequency: float
    # Of one claim or more during the contract, whatever its amount.
    claim_probability: float
    # Of one payment or more: a claim under the deductible costs nothing.
    payment_probability: float
    average_claim: float
    average_payment: float
    expected_claims: float
    safety: float
    expenses: float
    profit: float
    premium: float


def price(frequency: float, severity: float, amounts: Floats, terms: Terms) -> Price:
    """`amounts`: real claims, used for their spread. They are scaled to the severity."""
    scaled = amounts * (severity / float(amounts.mean()))
    paid = payments(scaled, terms)
    expected_number = frequency * terms.months / 12
    average_payment = float(paid.mean())
    expected_claims = expected_number * average_payment
    safety = expected_claims * terms.safety
    premium = (expected_claims + safety) / (1 - terms.expenses - terms.profit)
    return Price(
        yearly_frequency=frequency,
        claim_probability=float(1 - np.exp(-expected_number)),
        payment_probability=float(1 - np.exp(-expected_number * float((paid > 0).mean()))),
        average_claim=severity,
        average_payment=average_payment,
        expected_claims=expected_claims,
        safety=safety,
        expenses=premium * terms.expenses,
        profit=premium * terms.profit,
        premium=premium,
    )


def reasons(
    tariff: Tariff, cells: Cells, profile: dict[str, int]
) -> tuple[float, dict[str, float]]:
    """The cost of the average contract, then the factor of each variable of this one.

    Average cost x factors = expected cost of this profile, before the terms. For this kind
    of model, the logarithm of each factor is the exact SHAP value of the variable.
    """
    known = cells.select(~cells.is_test)
    start = np.log(tariff.base_frequency) + np.log(tariff.base_severity)
    factors = {}
    for name in tariff.frequency_factors:
        both = np.log(tariff.frequency_factors[name]) + np.log(tariff.severity_factors[name])
        usual = float(np.average(both[known.classes[name]], weights=known.exposure))
        start += usual
        factors[name] = float(np.exp(both[profile[name]] - usual))
    return float(np.exp(start)), factors


def margins(cells: Cells, tariff: Tariff, terms: Terms, variable: str) -> list[dict[str, Any]]:
    """Money in and out for each class of a variable, on contracts the model did not see.

    The deductible and the limit are left out: the data gives totals, not each claim.
    `flat_premiums` is what one price for everyone would bring, for the same total.
    """
    unseen = cells.select(cells.is_test)
    expected = unseen.exposure * tariff.frequency(unseen.classes) * tariff.severity(unseen.classes)
    premiums = expected * (1 + terms.safety) / (1 - terms.expenses - terms.profit)
    flat = unseen.exposure * premiums.sum() / unseen.exposure.sum()
    result = []
    for index, label in enumerate(VARIABLES[variable].classes):
        members = unseen.classes[variable] == index
        if members.any():
            result.append(
                {
                    "label": label,
                    "years": float(unseen.exposure[members].sum()),
                    "premiums": float(premiums[members].sum()),
                    "flat_premiums": float(flat[members].sum()),
                    "expected_claims": float(expected[members].sum()),
                    "observed_claims": float(unseen.amount[members].sum()),
                }
            )
    return result
