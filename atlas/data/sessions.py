"""Trading session counting — V2-013 exit logic.

Sessions, not calendar days: weekends and holidays do not advance the hold counter.
Uses daily bar count as the session metric (same as v1 STRATEGY_MAX_HOLD_DAYS).
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from atlas.data import bars


def count_sessions_since(symbol: str, entry_timestamp: str) -> int:
    """Count trading sessions (bars) since entry_timestamp until now.

    CONVENTION (rule 3): Entry day is hold=0. The next trading day is hold=1.
    EXIT_SESSIONS=5 means "exit when hold >= 5", i.e., after holding through 5 complete
    sessions beyond the entry day.

    Timeline example (September 2026):
        Mon 09-08: Entry fill (hold=0, entry session doesn't count)
        Tue 09-09: hold=1 (first session after entry)
        Wed 09-10: hold=2
        Thu 09-11: hold=3
        Fri 09-12: hold=4
        Mon 09-15: hold=5 → EXIT (if EXIT_SESSIONS=5)

    Weekends/holidays do NOT advance the counter (sessions = trading days, not calendar days).

    Args:
        symbol: Ticker symbol to fetch bars for
        entry_timestamp: ISO timestamp of entry fill (e.g., "2026-09-08T14:30:00.123Z")

    Returns:
        Number of complete trading sessions since entry (entry day = 0).
    """
    # Parse entry timestamp to date
    entry_dt = datetime.fromisoformat(entry_timestamp.replace('Z', '+00:00'))
    entry_date = entry_dt.date()

    # Fetch bars from entry date to now (bars.get_daily_bars handles current bar inclusion)
    # Requesting 30 days ensures we cover v1's longest hold period (20 days) with margin
    df = bars.get_daily_bars(symbol, lookback_days=30)

    if df.empty:
        # No bars available - position entered today, hold=0
        return 0

    # Filter to bars STRICTLY AFTER entry date
    # Entry date itself is hold=0 and does not count toward the hold period
    df.index = df.index.tz_localize(None)  # Strip timezone for comparison
    later_bars = df[df.index.date > entry_date]

    return len(later_bars)


def strategy_from_client_order_id(client_order_id: str) -> Optional[str]:
    """Extract strategy name from client_order_id if present.

    Format: "atlas-{strategy}-{uuid}" or "atlas-{uuid}" (no strategy).

    Returns:
        Strategy name if encoded, otherwise None (legacy orders without strategy prefix).

    V2-013: Opening strategy is recovered from the client_order_id prefix, not a separate
    column. Without this, we would need a strategy column added to the orders table.
    """
    parts = client_order_id.split('-')
    # Format: ["atlas", "strategy", "uuid"] or ["atlas", "uuid"]
    if len(parts) >= 3 and parts[0] == "atlas":
        # Has strategy prefix
        return parts[1]
    # Legacy or no strategy
    return None
