"""Conventional banks: they lend at interest and owe their deposits whatever happens."""

from app.modules.stress.bank import Assumptions, Bank, Borne, Reserves, Stress


def reserves(_: Bank) -> Reserves:
    return Reserves()


def share_losses(bank: Bank, stress: Stress, assumptions: Assumptions, reserves: Reserves) -> Borne:
    """The bank bears every credit loss. Rates change what it earns and what it pays."""
    healthy = bank.gross_financing * (1 - bank.npl_ratio)
    earned = stress.rate_rise * (bank.floating_share * healthy + bank.liquid_assets)
    paid = stress.rate_rise * bank.deposit_sensitivity * bank.deposits
    # Prudent choice: a gain on the margin is not counted.
    return Borne(credit=stress.credit, margin=max(0.0, paid - earned))
