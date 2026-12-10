"""Market (SPY) adjustment.

For every outcome column out_<decision>_<hold> the desk also stores
xout_<decision>_<hold> = stock return - beta x SPY return over the SAME window:
SPY is priced at the stock's entry minute and at its exit (10:30, the close, the
stop bar, or the close k sessions later). beta is pre_beta (120 prior sessions of
daily returns, known before the open), clipped to [0, 3]; missing -> 1.

Why: a 1-5 day hold in a rising market earns the market's drift, and many gaps share
the same market days; without this a "setup" can be the market moving everyone.
The tree scores xout_* when present (config.MARKET_ADJUST); raw out_* is kept.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np
import pandas as pd

NY = "America/New_York"
BETA_MIN, BETA_MAX = 0.0, 3.0  # beyond 3 the 120-day estimate is mostly noise from a few days


def beta_used(b) -> float:
    if b is None or pd.isna(b):
        return 1.0
    return float(min(max(b, BETA_MIN), BETA_MAX))


def price_before(spy: pd.DataFrame, t: pd.Timestamp) -> float:
    """SPY price at instant t: close of the last 1m bar that started before t
    (i.e. completed by t); before the first bar, that bar's open."""
    x = spy[spy["t"] <= t - pd.Timedelta(minutes=1)]
    if x.empty:
        return float(spy["o"].iloc[0]) if len(spy) else np.nan
    return float(x["c"].iloc[-1])


def bar_close(spy: pd.DataFrame, t: pd.Timestamp) -> float:
    x = spy[spy["t"] <= t]
    return float(x["c"].iloc[-1]) if len(x) else np.nan


def last_close(spy: pd.DataFrame) -> float:
    return float(spy["c"].iloc[-1]) if len(spy) else np.nan


def _at(day: pd.Timestamp, hh: int, mm: int) -> pd.Timestamp:
    return pd.Timestamp(day.year, day.month, day.day, hh, mm, tz=NY)


def excess(row, spy: Optional[pd.DataFrame], spy_daily: pd.Series) -> Dict[str, float]:
    """row: one event's features (with _t_* entry/exit times). spy: that session's regular
    1m SPY bars (tz NY). spy_daily: SPY daily closes indexed by session date."""
    day = pd.Timestamp(row["date"]).normalize()
    b = beta_used(row.get("pre_beta"))
    have_min = spy is not None and len(spy) > 0
    daily_idx = spy_daily.index.get_indexer([day])[0] if len(spy_daily) else -1

    def entry(decision):
        if decision == "close":
            return float(spy_daily.iloc[daily_idx]) if daily_idx >= 0 else np.nan
        if not have_min:
            return np.nan
        if decision == "open":
            t = row.get("_t_open")
            return price_before(spy, t if t is not None and not pd.isna(t) else _at(day, 9, 30))
        if decision == "or15":
            return price_before(spy, _at(day, 9, 45))
        t = row.get(f"_t_{decision}")
        return price_before(spy, t) if t is not None and not pd.isna(t) else np.nan

    def exit_(decision, hold):
        if hold.startswith("d"):
            k = int(hold[1:])
            j = daily_idx + k
            return float(spy_daily.iloc[j]) if daily_idx >= 0 and j < len(spy_daily) else np.nan
        if not have_min:
            return np.nan
        if hold == "1030":
            return price_before(spy, _at(day, 10, 30))
        if hold == "eods":
            ts = row.get(f"_ts_{decision}")
            if ts is not None and not pd.isna(ts):
                return bar_close(spy, ts)
        return last_close(spy)  # eod, or eods that was not stopped

    out: Dict[str, float] = {}
    for col, r in list(row.items()):
        if not col.startswith("out_") or r is None or pd.isna(r):
            continue
        decision, hold = col[4:].rsplit("_", 1)
        if hold not in ("1030", "eod", "eods") and not (hold.startswith("d") and hold[1:].isdigit()):
            continue  # mfe_up / mfe_dn are ranges, not trades
        e, x = entry(decision), exit_(decision, hold)
        if e and x and not np.isnan(e) and not np.isnan(x) and e > 0:
            out[f"x{col}"] = float(r) - b * (x / e - 1)
    return out
