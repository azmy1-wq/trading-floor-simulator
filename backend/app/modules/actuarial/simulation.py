"""Thousands of possible years for a portfolio of similar contracts."""

from dataclasses import dataclass

import numpy as np

from app.modules.actuarial.pricing import Price, Terms, payments
from app.modules.actuarial.risk_data import Floats

YEARS = 5000
SEED = 42
# One year in 200: the level used by the European rules on insurers, Solvency II.
CONFIDENCE = 0.995
BARS = 30
BLOCK = 2_000_000


@dataclass(frozen=True)
class Outcome:
    premiums: float
    expenses: float
    expected_claims: float
    average_claims: float
    # Claims of the worst year in 200.
    worst_claims: float
    # Share of the years in which claims and expenses exceed the premiums.
    loss_probability: float
    # Money needed beside the premiums to survive the worst year in 200.
    capital: float
    # Edges and numbers of years of the histogram of the results.
    edges: list[float]
    counts: list[int]


def _yearly_claims(contracts: int, price: Price, amounts: Floats, terms: Terms) -> Floats:
    random = np.random.default_rng(SEED)
    scaled = amounts * (price.average_claim / float(amounts.mean()))
    paid = payments(scaled, terms)
    expected_number = contracts * price.yearly_frequency * terms.months / 12
    numbers = random.poisson(expected_number, YEARS)
    totals = np.zeros(YEARS)
    # In blocks, so that a large portfolio does not fill the memory.
    years = np.arange(YEARS)
    step = max(1, int(BLOCK / max(expected_number, 1)))
    for first in range(0, YEARS, step):
        block = years[first : first + step]
        owners = np.repeat(block - first, numbers[block])
        drawn = paid[random.integers(0, len(paid), len(owners))]
        totals[block] = np.bincount(owners, weights=drawn, minlength=len(block))
    return totals


def simulate(
    contracts: int, premium: float, price: Price, amounts: Floats, terms: Terms
) -> Outcome:
    """`premium` is the price really charged, which may differ from the calculated one."""
    claims = _yearly_claims(contracts, price, amounts, terms)
    premiums = contracts * premium
    # Expenses follow the calculated price: a discount does not make the work cheaper.
    expenses = contracts * price.expenses
    results = premiums - expenses - claims
    worst = float(np.quantile(claims, CONFIDENCE))
    # One very bad year would crush the others on the drawing: it joins the first bar.
    low, high = np.quantile(results, 0.002), results.max()
    counts, edges = np.histogram(
        np.maximum(results, low), bins=BARS, range=(low, max(high, low + 1))
    )
    return Outcome(
        premiums=premiums,
        expenses=expenses,
        expected_claims=contracts * price.expected_claims,
        average_claims=float(claims.mean()),
        worst_claims=worst,
        loss_probability=float((results < 0).mean()),
        capital=max(0.0, worst + expenses - premiums),
        edges=[float(edge) for edge in edges],
        counts=[int(count) for count in counts],
    )
