"""Company ratios. None when a figure is missing or makes the ratio meaningless."""

from app.modules.analysis.schemas import Ratios
from app.modules.market.schemas import AccountsRead


def _divide(top: float | None, bottom: float | None) -> float | None:
    """A negative or zero denominator gives no usable ratio."""
    return None if top is None or bottom is None or bottom <= 0 else top / bottom


def company_ratios(price: float, accounts: list[AccountsRead]) -> Ratios | None:
    """`accounts`: published yearly accounts, latest first."""
    if not accounts:
        return None
    last = accounts[0]
    previous = accounts[1] if len(accounts) > 1 else None
    value = None if last.shares is None else price * last.shares
    growth = _divide(last.revenue, previous.revenue) if previous else None
    return Ratios(
        period_end=last.period_end,
        source=last.source,
        price_earnings=_divide(price, last.eps),
        price_book=_divide(value, last.equity),
        return_on_equity=_divide(last.net_income, last.equity),
        debt_to_equity=_divide(last.total_debt, last.equity),
        net_margin=_divide(last.net_income, last.revenue),
        revenue_growth=None if growth is None else growth - 1,
    )
