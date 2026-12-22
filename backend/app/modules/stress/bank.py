"""What the calculation needs to know."""

from dataclasses import dataclass, field
from typing import Literal

Category = Literal["conventional", "non_conventional"]


@dataclass(frozen=True)
class Bank:
    """Accounts of one year, in millions. Shares are fractions."""

    category: Category
    total_assets: float
    # Loans of a conventional bank, financing contracts of the other. Before provisions.
    gross_financing: float
    npl_ratio: float
    provisions: float
    liquid_assets: float
    fixed_income: float
    equities: float
    # Average duration of the bonds, in years.
    duration: float
    deposits: float
    equity: float
    tier1_capital: float
    total_capital: float
    risk_weighted_assets: float
    operating_income: float
    operating_costs: float
    # Provisions charged during the year.
    cost_of_risk: float
    net_income: float
    # Taxes and other items, as a share of the profit before them.
    tax_share: float
    # Share of the financing whose price follows the market rate.
    floating_share: float
    # Share of a rate rise that the bank passes on to its depositors.
    deposit_sensitivity: float
    # Non-conventional banks only.
    investment_accounts: float = 0
    distributed_profit: float = 0
    profit_reserve: float = 0
    risk_reserve: float = 0
    # Partnerships, where the bank shares the losses of the client.
    partnerships: float = 0


@dataclass(frozen=True)
class BorrowerModel:
    """Learned weights: effect of each variable on the log-odds of the bad loan ratio."""

    gdp: float
    unemployment: float
    interest_rate: float
    # Part of the past deviation still there one year later.
    persistence: float


@dataclass(frozen=True)
class Assumptions:
    loss_given_default: float
    # Share of a profit paid to the shareholders.
    payout: float
    # Share of the losses of investment accounts that the bank takes for itself.
    alpha: float
    tier1_minimum: float
    capital_minimum: float


@dataclass(frozen=True)
class Stress:
    """What one year adds to a usual one."""

    rate_rise: float
    share_fall: float
    credit: float


@dataclass
class Reserves:
    """Savings made in good years to protect the depositors. They are used once."""

    profit: float = 0
    risk: float = 0


@dataclass(frozen=True)
class Borne:
    """Who pays: the bank for its credit losses and its margin, or its depositors."""

    credit: float
    margin: float
    depositors: float = field(default=0)
