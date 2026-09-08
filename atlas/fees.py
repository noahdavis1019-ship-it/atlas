"""Fee model. Paper Alpaca charges nothing; Atlas charges itself anyway (rule: do
not assume zero commission).

Rates from Alpaca's Brokerage Fee Schedule effective 2026-09-01, read 2026-09-08
(docs/alpaca-facts.md). Re-check when that document changes.
"""
from __future__ import annotations

from dataclasses import dataclass

SCHEDULE_EFFECTIVE = "2026-09-01"
SCHEDULE_READ = "2026-09-08"

# stocks
STOCK_COMMISSION = 0.0
SEC_FEE_RATE = 0.0000206          # × sale value, sells only
TAF_STOCK_PER_SHARE = 0.000195    # sells only
TAF_STOCK_MAX_PER_TRADE = 9.79
CAT_PER_SHARE = 0.000003          # buys and sells

# options (per contract)
OPTION_COMMISSION = 0.0           # Trading API users pay no options commission
OCC_PER_CONTRACT = 0.025          # buys and sells
ORF_PER_CONTRACT = 0.015          # buys and sells
TAF_OPTION_PER_CONTRACT = 0.00329 # sells only
OPTION_MULTIPLIER = 100           # to verify against /v2/options/contracts before Phase 3


@dataclass(frozen=True)
class FeeBreakdown:
    commission: float
    sec: float
    taf: float
    cat: float
    occ: float = 0.0
    orf: float = 0.0

    @property
    def total(self) -> float:
        return self.commission + self.sec + self.taf + self.cat + self.occ + self.orf


def stock_fill_fees(side: str, qty: float, price: float) -> FeeBreakdown:
    """Regulatory fees on one stock fill. qty may be fractional."""
    value = qty * price
    cat = CAT_PER_SHARE * qty
    if side == "buy":
        return FeeBreakdown(STOCK_COMMISSION, 0.0, 0.0, cat)
    sec = SEC_FEE_RATE * value
    taf = min(TAF_STOCK_PER_SHARE * qty, TAF_STOCK_MAX_PER_TRADE)
    return FeeBreakdown(STOCK_COMMISSION, sec, taf, cat)


def option_fill_fees(side: str, contracts: int) -> FeeBreakdown:
    occ = OCC_PER_CONTRACT * contracts
    orf = ORF_PER_CONTRACT * contracts
    cat = CAT_PER_SHARE * contracts * OPTION_MULTIPLIER
    taf = TAF_OPTION_PER_CONTRACT * contracts if side == "sell" else 0.0
    return FeeBreakdown(OPTION_COMMISSION, 0.0, taf, cat, occ, orf)
