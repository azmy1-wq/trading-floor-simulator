"""Reverse stress test: how strong must a scenario be to bring a bank below the minimum?"""

from app.modules.stress import engine, shocks
from app.modules.stress.bank import Assumptions, Bank, BorrowerModel

STRONGEST = 10.0


def breaking_point(
    bank: Bank, scenario: shocks.Shocks, model: BorrowerModel, assumptions: Assumptions
) -> float | None:
    """The multiple of the scenario that breaks the bank.

    0 when it is below the minimum without any shock, None when ten times the scenario
    is not enough.
    """

    def holds(scale: float) -> bool:
        path = shocks.years(scenario, scale=scale)
        return engine.room(engine.project(bank, path, model, assumptions).years, assumptions) >= 0

    if not holds(0):
        return 0.0
    if holds(STRONGEST):
        return None
    low, high = 0.0, STRONGEST
    while high - low > 0.005:
        middle = (low + high) / 2
        low, high = (middle, high) if holds(middle) else (low, middle)
    return round(high, 2)
