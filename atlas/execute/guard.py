"""PDT guard. Every Alpaca account is a margin account (docs/alpaca-facts.md), so
the pattern-day-trader rule applies at $2,000 equity: 4 day trades in 5 business
days flags the account. Atlas never gets near it.

    MAX_DAYTRADES = 2   Alpaca reports daytrade_count over the rolling window.
                        3 is the last legal count; we refuse at 2 so that a
                        partial fill followed by a same-day exit — the only way
                        Atlas can day-trade by accident — still leaves a margin.

    Same-session exits are refused outright: a swing system has no business
    closing what it opened today, and that is the only way to create a day trade.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from atlas.execute.types import Account
from atlas.record.store import Store

MAX_DAYTRADES = 2


@dataclass(frozen=True)
class Refusal:
    reason: str
    detail: str

    def __str__(self) -> str:
        return f"refused: {self.reason} ({self.detail})"


def _session_date(iso: str) -> str:
    """Calendar date in New York of an ISO timestamp. Sessions are NY days."""
    ts = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    try:
        from zoneinfo import ZoneInfo
        return ts.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    except Exception:  # noqa: BLE001 — zoneinfo missing on a minimal system; UTC date is conservative enough
        return ts.astimezone(timezone.utc).date().isoformat()


def check_entry(acct: Account, cost: float) -> Optional[Refusal]:
    if acct.daytrade_count >= MAX_DAYTRADES:
        return Refusal("daytrade_count", f"daytrade_count={acct.daytrade_count} >= {MAX_DAYTRADES}")
    if cost > acct.spendable + 1e-9:
        return Refusal("spendable", f"spendable={acct.spendable:.2f} < cost={cost:.2f}")
    return None


def check_exit(store: Store, acct: Account, symbol: str, now_iso: str) -> Optional[Refusal]:
    if acct.daytrade_count >= MAX_DAYTRADES:
        return Refusal("daytrade_count", f"daytrade_count={acct.daytrade_count} >= {MAX_DAYTRADES}")
    today = _session_date(now_iso)
    buys_today = [f for f in store.fills(symbol) if f["side"] == "buy" and _session_date(f["filled_at"]) == today]
    if buys_today:
        return Refusal("same_session_exit",
                       f"{symbol} has {len(buys_today)} buy fill(s) in session {today}; exit would be a day trade")
    return None
