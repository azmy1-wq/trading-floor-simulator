"""The calculation, against figures worked out by hand."""

import math
from dataclasses import replace

import pytest

from app.modules.stress import engine, reasons, reverse, shocks
from app.modules.stress.bank import Assumptions, Bank, BorrowerModel
from app.modules.stress.shocks import FACTORS, Shocks

RULES = Assumptions(
    loss_given_default=0.5, payout=0.5, alpha=0.4, tier1_minimum=0.07, capital_minimum=0.10
)
MODEL = BorrowerModel(gdp=4, unemployment=5, interest_rate=2, persistence=0.8)
CONVENTIONAL = Bank(
    category="conventional",
    total_assets=1000,
    gross_financing=700,
    npl_ratio=0.10,
    provisions=40,
    liquid_assets=100,
    fixed_income=150,
    equities=50,
    duration=3,
    deposits=800,
    equity=100,
    tier1_capital=90,
    total_capital=110,
    risk_weighted_assets=800,
    operating_income=60,
    operating_costs=30,
    cost_of_risk=10,
    net_income=15,
    tax_share=0.25,
    floating_share=0.5,
    deposit_sensitivity=0.6,
)
NON_CONVENTIONAL = replace(
    CONVENTIONAL,
    category="non_conventional",
    floating_share=0.1,
    deposit_sensitivity=0,
    investment_accounts=500,
    distributed_profit=20,
    profit_reserve=1,
    risk_reserve=2,
    partnerships=70,
)
BANKS = pytest.mark.parametrize("bank", [CONVENTIONAL, NON_CONVENTIONAL])


def after(bank: Bank, scenario: Shocks) -> engine.Projection:
    return engine.project(bank, shocks.years(scenario), MODEL, RULES)


@BANKS
def test_without_shocks_each_year_repeats_the_published_one(bank: Bank) -> None:
    calm = after(bank, {})
    assert set(calm.losses.values()) == {0}
    for number, year in enumerate(calm.years):
        assert year["npl_ratio"] == pytest.approx(0.10)
        assert year["roe"] == pytest.approx(0.15)
        # Half of the profit of 15 stays in the bank each year.
        assert year["capital_ratio"] == pytest.approx((110 + 7.5 * number) / 800)


def test_conventional_bank_by_hand() -> None:
    result = after(
        CONVENTIONAL,
        {"interest_rate": [2, 2, 2], "equity_market": [20, 0, 0], "default_rate": [100, 0, 0]},
    )
    # Bonds: 150 x 3 years x 2% = 9. Shares: 50 x 20% = 10.
    assert result.losses["market"] == pytest.approx(19)
    # Each year: pays 2% x 60% x 800 = 9.6, earns 2% x (50% x 630 + 100) = 8.3.
    assert result.losses["margin"] == pytest.approx(3 * 1.3)
    # A usual year has 10 / 50% = 20 of new bad loans. The shock doubles them. The model
    # adds 2 x 50% x 2% = 0.02 to the log-odds, of which 80% stays each year.
    start = math.log(0.1 / 0.9)
    ratios = [1 / (1 + math.exp(-start - rise)) for rise in (0, 0.02, 0.016, 0.0128)]
    first = 0.5 * (20 + 700 * (ratios[1] - ratios[0]))
    # Later the ratio of the model goes down, but provisions are not released.
    assert result.losses["credit"] == pytest.approx(first)
    assert result.years[1]["npl_ratio"] == pytest.approx(ratios[1] + 20 / 700)
    assert result.years[3]["npl_ratio"] == pytest.approx(ratios[3] + 20 / 700)
    # Year 1: 60 - 30 - 10 = 20 of usual profit, minus the losses. A loss is not taxed or shared.
    loss = 20 - first - 19 - 1.3
    assert loss < 0
    assert result.years[1]["capital_ratio"] == pytest.approx((110 + loss) / 800)
    # Year 2: profit 20 - 1.3 = 18.7, minus 25% of taxes, of which half is kept.
    assert result.years[2]["capital_ratio"] == pytest.approx((110 + loss + 18.7 * 0.375) / 800)
    assert result.years[2]["roe"] == pytest.approx(0.187 * 0.75)
    assert result.years[1]["liquidity"] == pytest.approx((100 + 141 + 40) / 800)


def test_non_conventional_bank_by_hand() -> None:
    result = after(
        NON_CONVENTIONAL,
        {"interest_rate": [5, 5, 5], "equity_market": [30, 0, 0], "default_rate": [200, 0, 0]},
    )
    ratio = 1 / (1 + math.exp(-math.log(0.1 / 0.9) - 2 * 0.1 * 0.05))
    # New bad loans: 40, and those of the model. The partnerships lose 30% of 70 = 21.
    losses = 0.5 * (40 + 700 * (ratio - 0.1)) + 21
    # Investment accounts fund half of the assets, and carry 60% of their losses.
    shared = losses * 0.5 * 0.6
    # The reserve pays 2 first.
    assert result.losses["depositors"] == pytest.approx(shared - 2)
    assert result.losses["credit"] == pytest.approx(losses - shared)
    # To keep depositors: 5% x 40% x 500 = 10. Earned: 5% x (10% x 630 + 100) = 8.15.
    # The profit reserve pays 1 of the difference, once in three years.
    assert result.losses["margin"] == pytest.approx(3 * 1.85 - 1)
    # Bonds: 150 x 3 years x 5% = 22.5. Shares: 15.
    assert result.losses["market"] == pytest.approx(22.5 + 15)
    # Today: 400 of assets belong to investors, minus reserves of 3, counted for 40%.
    assert result.years[0]["shared_capital_ratio"] == pytest.approx(110 / (400 + 0.4 * 397))


def test_depositors_never_lose_more_than_their_profit() -> None:
    bank = replace(NON_CONVENTIONAL, distributed_profit=8)
    result = after(bank, {"default_rate": [500, 0, 0]})
    # 100 of new bad loans, half lost. The depositors' part is 15, of which the reserve pays 2.
    assert result.losses["depositors"] == pytest.approx(8)
    assert result.losses["credit"] == pytest.approx(50 - 2 - 8)


def test_weaker_guarantees_also_cost_on_old_bad_loans() -> None:
    result = after(CONVENTIONAL, {"asset_quality": [20, 20, 20]})
    # Recovered: 50% x 80% = 40%. On 70 of old bad loans, 10% more is lost, once.
    # On the 20 of usual new ones, 10% more each year.
    assert result.losses["credit"] == pytest.approx(7 + 3 * 2)


@BANKS
@pytest.mark.parametrize("factor", FACTORS)
def test_a_stronger_shock_never_helps(bank: Bank, factor: shocks.Factor) -> None:
    top = shocks.LIMITS[factor]
    ratios = [
        after(bank, {factor: [top * step / 20] * 3}).years[-1]["capital_ratio"]
        for step in range(21)
    ]
    assert all(later <= earlier + 1e-12 for earlier, later in zip(ratios, ratios[1:], strict=False))
    assert ratios[-1] < ratios[0]


CRISIS: Shocks = {
    "interest_rate": [2, 2, 1],
    "equity_market": [40, 10, 0],
    "unemployment": [2, 4, 6],
    "gdp": [4, 2, 0],
    "default_rate": [50, 50, 25],
    "asset_quality": [10, 15, 15],
    "income": [10, 10, 5],
}


@BANKS
def test_the_shares_of_the_shocks_add_up(bank: Bank) -> None:
    parts = reasons.split_by_shock(bank, CRISIS, MODEL, RULES)
    assert set(parts) == set(FACTORS)
    calm, stressed = after(bank, {}).years[-1], after(bank, CRISIS).years[-1]
    for indicator, value in stressed.items():
        total = sum(effects[indicator] for effects in parts.values())
        assert total == pytest.approx(value - calm[indicator], abs=1e-12)
    # Share prices have no effect on bad loans.
    assert parts["equity_market"]["npl_ratio"] == pytest.approx(0, abs=1e-12)
    # A factor that does not move is not mentioned.
    assert set(reasons.split_by_shock(bank, {"gdp": [4, 0, 0]}, MODEL, RULES)) == {"gdp"}


def test_both_rules_agree_on_a_conventional_bank() -> None:
    other = replace(CONVENTIONAL, category="non_conventional")
    expected = after(CONVENTIONAL, CRISIS)
    result = after(other, CRISIS)
    assert result.losses == pytest.approx(expected.losses)
    assert result.losses["margin"] > 0
    assert result.years[-1]["capital_ratio"] == pytest.approx(expected.years[-1]["capital_ratio"])


def test_the_reasons_of_a_difference_add_up() -> None:
    def impact(bank: Bank) -> float:
        return reasons.capital_impact(bank, CRISIS, MODEL, RULES)

    effects = reasons.split_by_characteristic(NON_CONVENTIONAL, CONVENTIONAL, CRISIS, MODEL, RULES)
    assert sum(effects.values()) == pytest.approx(impact(NON_CONVENTIONAL) - impact(CONVENTIONAL))
    # These two banks differ only by their business model.
    moving = {group for group, effect in effects.items() if abs(effect) > 1e-12}
    assert moving == {"rate_link", "risk_sharing", "partnerships"}
    # Its depositors protect the bank, its partnerships expose it.
    assert effects["risk_sharing"] > 0 > effects["partnerships"]
    # The size of a bank changes nothing.
    larger = replace(
        CONVENTIONAL, **{name: getattr(CONVENTIONAL, name) * 7 for name in reasons.AMOUNTS}
    )
    assert impact(larger) == pytest.approx(impact(CONVENTIONAL))
    assert reasons.average([larger, CONVENTIONAL]).total_capital == pytest.approx(11)


@BANKS
def test_breaking_point(bank: Bank) -> None:
    point = reverse.breaking_point(bank, CRISIS, MODEL, RULES)
    assert point is not None

    def room(scale: float) -> float:
        path = shocks.years(CRISIS, scale=scale)
        return engine.room(engine.project(bank, path, MODEL, RULES).years, RULES)

    assert room(point - 0.02) > 0 > room(point + 0.02)
    weak = replace(bank, total_capital=50)
    assert reverse.breaking_point(weak, CRISIS, MODEL, RULES) == 0
    assert reverse.breaking_point(bank, {"interest_rate": [0.01, 0, 0]}, MODEL, RULES) is None


def test_levels() -> None:
    def judge(capital: float) -> str:
        bank = replace(CONVENTIONAL, total_capital=capital, tier1_capital=capital)
        return engine.level(after(bank, {}).years, RULES)

    # With 7.5 more after one year, on 800 of assets: 13%, 11% and 9%.
    assert [judge(96.5), judge(80.5), judge(64.5)] == ["solid", "fragile", "below_minimum"]
