"""Scalp stage: intraday edges on liquid names, every session, not only gap days.

Noah (2026-12-17): "find just a profitable scalping trading strategy anytime, any TA or
financial or quant confluence and math and probability". So rows are (symbol, session,
decision time) for a fixed liquid list, and the tree looks for conditions under which the
day's move so far continues (with_gap) or reverts (against_gap) over minutes to the close.

Timing (no lookahead): at decision time T (e.g. 10:00) the features use 1-minute bars that
CLOSED by T (labels < T); the entry is the OPEN of the bar labelled T; exits are the open of
the bar labelled T+h, or the last regular bar's close for eod.

gap_dir here is the sign of the move from the open to T ("the day's direction so far"), so
with_gap = momentum and against_gap = reversal, and the tree's side logic is unchanged.
Outcomes are raw (no SPY adjustment): over minutes the market move is the trade.
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

# minutes after 09:30 for each decision
DECISIONS = {"t0945": 15, "t1000": 30, "t1030": 60, "t1100": 90, "t1400": 270, "t1500": 330, "t1530": 360}
HOLD_MIN = {"m15": 15, "m30": 30, "m60": 60}
SESSION_MIN = 390
ATR_DAYS = 14   # usual ATR length; daily ranges from the regular session
RELVOL_DAYS = 20  # same-time-of-day volume baseline, the desk's liquidity window


def holds_for(decision: str) -> tuple:
    k = DECISIONS[decision]
    return tuple(h for h, m in HOLD_MIN.items() if k + m < SESSION_MIN) + ("eod",)


HOLDS = {d: holds_for(d) for d in DECISIONS}


def _last(v: np.ndarray) -> float:
    ok = v[~np.isnan(v)]
    return float(ok[-1]) if len(ok) else np.nan


def regular(m: pd.DataFrame) -> pd.DataFrame:
    """Regular-session bars with minute index k (0 = 09:30 bar) and session date."""
    t = pd.to_datetime(m["t"], utc=True).dt.tz_convert("America/New_York")
    k = (t.dt.hour * 60 + t.dt.minute) - 570
    x = m.assign(t=t, k=k, date=t.dt.normalize().dt.tz_localize(None))
    return x[(x["k"] >= 0) & (x["k"] < SESSION_MIN)].sort_values("t")


def symbol_rows(sym: str, m: pd.DataFrame, spy_open_ret: Dict = None) -> pd.DataFrame:
    """One row per (session, decision) for one symbol's 1-minute bars (any hours)."""
    x = regular(m)
    if x.empty:
        return pd.DataFrame()
    days = []
    for d, g in x.groupby("date", sort=True):
        arr = {c: np.full(SESSION_MIN, np.nan) for c in ("o", "h", "l", "c", "v")}
        kk = g["k"].to_numpy()
        for c in arr:
            arr[c][kk] = g[c].to_numpy(dtype=float)
        days.append((d, arr))
    # daily stats for ATR / prior close / volume baseline
    dclose = np.array([_last(a["c"]) for _, a in days])
    drange = np.array([(np.nanmax(a["h"]) - np.nanmin(a["l"])) / c if c == c and c else np.nan
                       for (_, a), c in zip(days, dclose)])
    cumv = np.array([np.nancumsum(a["v"]) for _, a in days])  # (days, 390)
    out = []
    for i, (d, a) in enumerate(days):
        if i == 0 or np.isnan(a["o"][0]):
            continue
        prev_c = dclose[i - 1]
        atr = np.nanmean(drange[max(0, i - ATR_DAYS):i]) if i >= 5 else np.nan
        base_v = np.nanmean(cumv[max(0, i - RELVOL_DAYS):i], axis=0) if i >= 5 else None
        op = a["o"][0]
        last_c = _last(a["c"])
        prev_ret = dclose[i - 1] / dclose[i - 2] - 1 if i >= 2 else np.nan
        for dec, k in DECISIONS.items():
            past = slice(0, k)  # bars that closed by T
            c_now = a["c"][k - 1]
            entry = a["o"][k]
            if np.isnan(c_now) or np.isnan(entry):
                continue
            hi, lo = np.nanmax(a["h"][past]), np.nanmin(a["l"][past])
            pv = a["v"][past]
            typ = (a["h"][past] + a["l"][past] + a["c"][past]) / 3
            vwap = np.nansum(typ * pv) / np.nansum(pv) if np.nansum(pv) > 0 else np.nan
            r_open = c_now / op - 1
            row = {"symbol": sym, "date": d, "decision": dec, "gap_dir": float(np.sign(r_open)),
                   "sc_gap": op / prev_c - 1, "sc_ret_open": r_open,
                   "sc_ret_open_atr": r_open / atr if atr else np.nan,
                   "sc_ret_30": c_now / a["c"][k - 31] - 1 if k >= 31 and a["c"][k - 31] == a["c"][k - 31] else np.nan,
                   "sc_vwap_dist_atr": (c_now / vwap - 1) / atr if atr and vwap == vwap else np.nan,
                   "sc_range_pos": (c_now - lo) / (hi - lo) if hi > lo else np.nan,
                   "sc_range_atr": (hi - lo) / op / atr if atr else np.nan,
                   "sc_relvol": cumv[i][k - 1] / base_v[k - 1] if base_v is not None and base_v[k - 1] > 0 else np.nan,
                   "sc_atr_pct": atr, "sc_prev_ret": prev_ret, "sc_dow": pd.Timestamp(d).dayofweek,
                   "sc_minute": k}
            if spy_open_ret is not None:
                row["sc_spy_ret_open"] = spy_open_ret.get((d, dec), np.nan)
            for h, mins in HOLD_MIN.items():
                if h in HOLDS[dec]:
                    ex = a["o"][k + mins]
                    row[f"out_{dec}_{h}"] = ex / entry - 1
            row[f"out_{dec}_eod"] = last_c / entry - 1
            out.append(row)
    return pd.DataFrame(out)


def build_scalp_table(minutes: Dict[str, pd.DataFrame], spy: str = "SPY") -> pd.DataFrame:
    """Rows for every symbol; SPY's own open->T return is added as sc_spy_ret_open."""
    spy_ret = None
    if spy in minutes:
        s = symbol_rows(spy, minutes[spy])
        if not s.empty:
            spy_ret = {(d, dec): r for d, dec, r in zip(s["date"], s["decision"], s["sc_ret_open"])}
    parts = [symbol_rows(sym, m, spy_ret) for sym, m in minutes.items()]
    parts = [p for p in parts if not p.empty]
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts, ignore_index=True)
    # one table, decisions side by side: each decision's rows carry only its out_ columns
    return df


def seeds() -> List[dict]:
    out = []
    for dec, holds in HOLDS.items():
        for h in holds:
            out.append({"id": f"S-{dec}-{h}", "filter": "True", "side": "with_gap",
                        "decision": dec, "hold": h,
                        "rationale": f"Baseline scalp: every liquid name at {dec[1:3]}:{dec[3:]}, "
                        f"trade the day's move so far (with_gap = momentum), exit {h}. Splits look "
                        "for the conditions (VWAP distance, relative volume, range, gap, SPY) "
                        "under which it continues or reverts."})
    return out
