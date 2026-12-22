from dataclasses import replace

import numpy as np
import pytest
from sklearn.linear_model import GammaRegressor, PoissonRegressor

from app.modules.actuarial import pricing, risk_data, simulation
from app.modules.actuarial.pricing import Terms
from app.modules.actuarial.risk_data import VARIABLES, Cells, Floats

PLAIN = Terms(months=12, deductible=0, limit=None, safety=0, expenses=0, profit=0)
AMOUNTS = np.array([100.0, 300.0, 800.0])


@pytest.fixture(scope="module")
def grouped() -> tuple[Cells, Floats]:
    return risk_data.group(risk_data.simulate())


@pytest.fixture(scope="module")
def cells(grouped: tuple[Cells, Floats]) -> Cells:
    return grouped[0]


def test_values_find_their_class() -> None:
    age = VARIABLES["driver_age"]
    assert [age.index(value) for value in (18, 20, 21, 70, 71, 99)] == [0, 0, 1, 5, 6, 6]
    assert list(age.indexes([18, 20, 21, 70, 71, 99])) == [0, 0, 1, 5, 6, 6]
    assert VARIABLES["area"].index("C") == 2
    for variable in VARIABLES.values():
        assert variable.starts is None or len(variable.starts) == len(variable.classes)


def test_grouping_keeps_the_totals() -> None:
    policies = risk_data.simulate(5000)
    cells, amounts = risk_data.group(policies)
    assert cells.contracts.sum() == 5000
    assert cells.exposure.sum() == pytest.approx(policies.exposure.sum())
    assert cells.amount.sum() == pytest.approx(policies.amounts.sum())
    # The test part gives no amount to the prices.
    assert amounts.sum() == pytest.approx(cells.amount[~cells.is_test].sum())
    copy = Cells.from_json(cells.to_json())
    assert copy.exposure.tolist() == cells.exposure.tolist()


def test_claims_without_payment_are_left_out() -> None:
    values = {name: [item.classes[0]] * 2 for name, item in VARIABLES.items() if not item.starts}
    values |= {name: [50, 50] for name, item in VARIABLES.items() if item.starts}
    policies = risk_data.Policies(
        values, np.ones(2), np.array([1.0, 2.0]), np.array([500.0]), np.array([1])
    )
    assert risk_data.group(policies)[0].claims.sum() == 1


@pytest.mark.parametrize(("power", "reference"), [(1, PoissonRegressor), (2, GammaRegressor)])
def test_the_method_agrees_with_scikit_learn(
    power: int, reference: type[PoissonRegressor] | type[GammaRegressor]
) -> None:
    random = np.random.default_rng(1)
    inputs = random.integers(0, 2, (400, 3)).astype(float)
    mean = np.exp(-1 + inputs @ np.array([0.5, -0.3, 0.8]))
    average = random.poisson(mean) + 0.01 if power == 1 else random.gamma(2, mean / 2)
    weight = random.uniform(0.2, 1, 400)
    ours = pricing.fit(np.column_stack([np.ones(400), inputs]), average, weight, power)
    model = reference(alpha=0, tol=1e-9, max_iter=2000).fit(inputs, average, sample_weight=weight)
    assert ours == pytest.approx([model.intercept_, *model.coef_], abs=1e-4)


def test_expected_claims_are_close_to_observed_ones(cells: Cells) -> None:
    tariff = pricing.learn(cells, list(VARIABLES))
    metrics = pricing.judge(cells, tariff)
    assert metrics["expected_claims"] == pytest.approx(metrics["observed_claims"], rel=0.05)
    assert metrics["expected_cost"] == pytest.approx(metrics["observed_cost"], rel=0.1)
    assert metrics["explained"] > 0.03
    # Young drivers were given 1.8 times more claims.
    ages = tariff.frequency_factors["driver_age"]
    assert ages[0] / ages[4] == pytest.approx(1.8, rel=0.15)
    observed = [group["observed"] for group in metrics["groups"]]
    assert observed[-1] > 1.3 * observed[0]
    # Only the chosen variables count.
    assert list(pricing.learn(cells, ["fuel"]).frequency_factors) == ["fuel"]


def test_the_training_total_is_respected(cells: Cells) -> None:
    tariff = pricing.learn(cells, ["driver_age", "area"])
    known = cells.select(~cells.is_test)
    cost = known.exposure * tariff.frequency(known.classes) * tariff.severity(known.classes)
    assert cost.sum() == pytest.approx(known.amount.sum())


def test_a_price_calculated_by_hand() -> None:
    terms = Terms(months=6, deductible=100, limit=700, safety=0.1, expenses=0.2, profit=0.05)
    price = pricing.price(0.2, 400, AMOUNTS, terms)
    # Claims of 100, 300 and 800 give payments of 0, 200 and 600.
    assert price.average_payment == pytest.approx(800 / 3)
    assert price.expected_claims == pytest.approx(0.1 * 800 / 3)
    assert price.premium == pytest.approx(0.1 * 800 / 3 * 1.1 / 0.75)
    assert price.claim_probability == pytest.approx(1 - np.exp(-0.1))
    assert price.payment_probability == pytest.approx(1 - np.exp(-0.2 / 3))
    parts = price.expected_claims + price.safety + price.expenses + price.profit
    assert price.premium == pytest.approx(parts)


def test_probabilities_stay_between_zero_and_one() -> None:
    for frequency in (0.0, 0.01, 1.0, 50.0):
        price = pricing.price(frequency, 400, AMOUNTS, PLAIN)
        assert 0 <= price.payment_probability <= price.claim_probability <= 1


def test_factors_lead_from_the_average_cost_to_the_profile(cells: Cells) -> None:
    tariff = pricing.learn(cells, list(VARIABLES))
    profile = {name: 0 for name in VARIABLES}
    average, factors = pricing.reasons(tariff, cells, profile)
    classes = {name: np.array([index]) for name, index in profile.items()}
    cost = float((tariff.frequency(classes) * tariff.severity(classes))[0])
    assert average * np.prod(list(factors.values())) == pytest.approx(cost)
    assert factors["driver_age"] > 1.5


def test_margins_are_premiums_minus_claims_of_unseen_contracts(cells: Cells) -> None:
    tariff = pricing.learn(cells, list(VARIABLES))
    terms = replace(PLAIN, expenses=0.2, profit=0.05)
    rows = pricing.margins(cells, tariff, terms, "driver_age")
    assert len(rows) == 7
    unseen = cells.select(cells.is_test)
    assert sum(row["observed_claims"] for row in rows) == pytest.approx(unseen.amount.sum())
    for row in rows:
        assert row["premiums"] == pytest.approx(row["expected_claims"] / 0.75)
    # One price for everyone is too low for young drivers.
    assert rows[0]["flat_premiums"] < rows[0]["premiums"]
    total = sum(row["premiums"] for row in rows)
    assert sum(row["flat_premiums"] for row in rows) == pytest.approx(total)


def test_the_simulation_agrees_with_the_formula() -> None:
    terms = replace(PLAIN, expenses=0.2, profit=0.05)
    price = pricing.price(0.1, 400, AMOUNTS, terms)
    outcome = simulation.simulate(1000, price.premium, price, AMOUNTS, terms)
    assert outcome.average_claims == pytest.approx(outcome.expected_claims, rel=0.01)
    # Sum of a Poisson number of payments: variance = number x average of the squares.
    deviation = np.sqrt(100 * np.mean(AMOUNTS**2))
    assert outcome.worst_claims == pytest.approx(40_000 + 2.6 * deviation, rel=0.05)
    assert sum(outcome.counts) == simulation.YEARS
    assert 0 < outcome.loss_probability < 0.5
    # A lower price for the same risk loses more often and needs more money.
    cheap = simulation.simulate(1000, price.premium * 0.8, price, AMOUNTS, terms)
    assert cheap.loss_probability > outcome.loss_probability
    assert cheap.capital == pytest.approx(outcome.capital + 0.2 * outcome.premiums)


def test_a_simulation_in_blocks_gives_the_same_totals(monkeypatch: pytest.MonkeyPatch) -> None:
    price = pricing.price(0.1, 400, AMOUNTS, PLAIN)
    whole = simulation.simulate(1000, 50, price, AMOUNTS, PLAIN)
    monkeypatch.setattr(simulation, "BLOCK", 5000)
    assert simulation.simulate(1000, 50, price, AMOUNTS, PLAIN) == whole


def test_a_portfolio_without_claims_is_accepted() -> None:
    terms = replace(PLAIN, deductible=10_000)
    price = pricing.price(0.1, 400, AMOUNTS, terms)
    assert price.premium == 0
    outcome = simulation.simulate(1, 0, price, AMOUNTS, terms)
    assert (outcome.worst_claims, sum(outcome.counts)) == (0, simulation.YEARS)
