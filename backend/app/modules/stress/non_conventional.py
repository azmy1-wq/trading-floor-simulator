"""Non-conventional banks: no interest, but sales with a margin, leases and partnerships.

- Investment accounts share the profits and the losses of what they finance.
- To keep these depositors, the bank takes a part of their losses for itself. This
  part is called alpha.
- Two reserves absorb a shock first: one for the profits, one for the losses.
- A sale with a fixed margin keeps its price when market rates rise.
- In a partnership, the bank loses with its client.
"""

from app.modules.stress.bank import Assumptions, Bank, Borne, Reserves, Stress


def reserves(bank: Bank) -> Reserves:
    return Reserves(profit=bank.profit_reserve, risk=bank.risk_reserve)


def _funded_by_investors(bank: Bank) -> float:
    return min(bank.investment_accounts / bank.total_assets, 1.0)


def share_losses(bank: Bank, stress: Stress, assumptions: Assumptions, reserves: Reserves) -> Borne:
    losses = stress.credit + stress.share_fall * bank.partnerships
    shared = losses * _funded_by_investors(bank) * (1 - assumptions.alpha)
    # Depositors lose at most their profit of the year. The bank pays the rest.
    from_reserve = min(shared, reserves.risk)
    reserves.risk -= from_reserve
    from_depositors = min(shared - from_reserve, bank.distributed_profit)

    # Depositors could leave for a better rate elsewhere: the bank gives up income to match it.
    healthy = bank.gross_financing * (1 - bank.npl_ratio)
    earned = stress.rate_rise * (bank.floating_share * healthy + bank.liquid_assets)
    paid = stress.rate_rise * (
        assumptions.alpha * bank.investment_accounts
        # Ordinary deposits earn nothing here, so their sensitivity is zero. With the figures of
        # a conventional bank, these rules give the same result as those of its own category.
        + bank.deposit_sensitivity * bank.deposits
    )
    margin = max(0.0, paid - earned)
    from_profit_reserve = min(margin, reserves.profit)
    reserves.profit -= from_profit_reserve
    return Borne(
        credit=losses - from_reserve - from_depositors,
        margin=margin - from_profit_reserve,
        depositors=from_depositors,
    )


def shared_assets(bank: Bank, assumptions: Assumptions) -> float:
    """Risk-weighted assets when only the part alpha of the investment accounts counts."""
    theirs = bank.risk_weighted_assets * _funded_by_investors(bank)
    counted = max(0.0, theirs - bank.profit_reserve - bank.risk_reserve)
    return bank.risk_weighted_assets - theirs + assumptions.alpha * counted
