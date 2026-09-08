"""Entry guard: refuse what the account cannot pay for.

There is deliberately no day-trade rule here. Operator decision 2026-09-08: the
paper broker is Alpaca, the eventual funded broker will be Robinhood via its
MCP, and the trading-rule regime (cash-account settlement vs. margin PDT)
depends on which Robinhood account type is chosen. Whichever it is, it will be
a broker-specific guard added in the broker layer when that broker exists —
not a rule baked into Atlas now for an account it will never trade.

    cost > spendable  Alpaca's non_marginable_buying_power. Admits any entry the
                      account can pay for in full at 1×; rejects anything that
                      would rely on margin. Paper Alpaca would accept the order
                      anyway (multiplier 2 at $2k); we refuse it because a
                      $2,000 system that borrows is not the system being tested.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from atlas.execute.types import Account


@dataclass(frozen=True)
class Refusal:
    reason: str
    detail: str

    def __str__(self) -> str:
        return f"refused: {self.reason} ({self.detail})"


def check_entry(acct: Account, cost: float) -> Optional[Refusal]:
    if cost > acct.spendable + 1e-9:
        return Refusal("spendable", f"spendable={acct.spendable:.2f} < cost={cost:.2f}")
    return None
