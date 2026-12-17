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


PM_START = -330  # 04:00, Alpaca's earliest extended-hours bar, in minutes from 09:30
RSI_LEN = 14     # Wilder's usual length
BB_LEN = 20      # Bollinger's usual length, on 1-minute closes
OR_SHORT, OR_LONG = 15, 30  # opening ranges the desk's traders watch (first 15 and 30 minutes)
NR_DAYS = 7      # NR7: narrowest range of the last 7 sessions (Crabel)
HI_DAYS = 20     # 20-day high, the same one-month window as the volume baseline
MONTH_END_DAYS = 2  # last two sessions of the month, when rebalancing flows show up


def _rsi(c: np.ndarray) -> float:
    c = c[~np.isnan(c)]
    if len(c) < RSI_LEN + 1:
        return np.nan
    d = np.diff(c[-(RSI_LEN + 1):])
    up, dn = d[d > 0].sum(), -d[d < 0].sum()
    if up + dn == 0:
        return 50.0
    return float(100 * up / (up + dn))


def _ema(c: np.ndarray, n: int) -> float:
    c = c[~np.isnan(c)]
    if len(c) < n:
        return np.nan
    a, e = 2 / (n + 1), c[0]
    for v in c[1:]:
        e = a * v + (1 - a) * e
    return float(e)


def is_opex(d: pd.Timestamp) -> bool:
    """Third Friday of the month: monthly options expiry."""
    return d.dayofweek == 4 and 15 <= d.day <= 21


def month_end_flags(days) -> List[int]:
    """1 for the last MONTH_END_DAYS sessions of each month in a sorted list of sessions."""
    days = [pd.Timestamp(d) for d in days]
    out = []
    for i, d in enumerate(days):
        later = [x for x in days[i + 1:i + 1 + MONTH_END_DAYS] if x.month == d.month]
        # near the end of the list, fall back on the calendar: few business days left in the month
        if i + MONTH_END_DAYS >= len(days):
            left = len(pd.bdate_range(d + pd.Timedelta(days=1), d + pd.offsets.MonthEnd(0)))
            out.append(int(left < MONTH_END_DAYS))
        else:
            out.append(int(len(later) < MONTH_END_DAYS))
    return out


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
    t = pd.to_datetime(m["t"], utc=True).dt.tz_convert("America/New_York")
    kk_all = (t.dt.hour * 60 + t.dt.minute) - 570
    pm = m.assign(k=kk_all, date=t.dt.normalize().dt.tz_localize(None))
    pm = pm[(pm["k"] >= PM_START) & (pm["k"] < 0)]
    pm_by = {d: (g["c"].to_numpy(float), g["v"].to_numpy(float), g["k"].to_numpy())
             for d, g in pm.sort_values("k").groupby("date")}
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
    dhigh = np.array([np.nanmax(a["h"]) for _, a in days])
    dlow = np.array([np.nanmin(a["l"]) for _, a in days])
    dates = [d for d, _ in days]
    mend = month_end_flags(dates)
    pm_vol = np.array([np.nansum(pm_by[d][1]) if d in pm_by else np.nan for d in dates])
    # 1-minute log-return std at each minute across recent days, for the realized-vol ratio
    lr = np.array([np.diff(np.log(a["c"]), prepend=np.nan) for _, a in days])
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
        # premarket: last premarket close vs prior close, premarket volume vs its 20-day mean
        if d in pm_by and len(pm_by[d][0]):
            pm_ret = pm_by[d][0][-1] / prev_c - 1
            base_pm = np.nanmean(pm_vol[max(0, i - RELVOL_DAYS):i]) if i >= 5 else np.nan
            pm_relvol = pm_vol[i] / base_pm if base_pm and base_pm == base_pm else np.nan
        else:
            pm_ret, pm_relvol = np.nan, np.nan
        prev_rng = (dhigh[i - 1] - dlow[i - 1]) / prev_c
        nr7 = float(i >= NR_DAYS and prev_rng <= np.nanmin(
            (dhigh[i - NR_DAYS:i] - dlow[i - NR_DAYS:i]) / dclose[i - NR_DAYS:i]))
        ret_5d = prev_c / dclose[i - 6] - 1 if i >= 6 else np.nan
        hi20 = np.nanmax(dhigh[max(0, i - HI_DAYS):i])
        rv_base = np.nanstd(lr[max(0, i - RELVOL_DAYS):i, 1:], axis=0) if i >= 5 else None
        dts = pd.Timestamp(d)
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
            cp = a["c"][past]
            f = {}
            for n, nm in ((OR_SHORT, "or15"), (OR_LONG, "or30")):
                if k > n:
                    oh, ol = np.nanmax(a["h"][:n]), np.nanmin(a["l"][:n])
                    f[f"sc_{nm}_pos"] = (c_now - ol) / (oh - ol) if oh > ol else np.nan
                else:
                    f[f"sc_{nm}_pos"] = np.nan
                    oh = ol = np.nan
                if nm == "or15":
                    # signed distance beyond the 15-minute range, in ATR; 0 inside it
                    br = (c_now - oh) if c_now > oh else (c_now - ol) if c_now < ol else 0.0
                    f["sc_or15_break_atr"] = br / op / atr if atr and oh == oh else np.nan
            f["sc_rsi14"] = _rsi(cp)
            f["sc_rsi14_5m"] = _rsi(a["c"][4:k:5])
            e9, e21 = _ema(a["c"][4:k:5], 9), _ema(a["c"][4:k:5], 21)
            f["sc_ema9_21_atr"] = (e9 - e21) / op / atr if atr and e21 == e21 else np.nan
            f["sc_ret_5"] = c_now / a["c"][k - 6] - 1 if k >= 6 else np.nan
            f["sc_ret_15"] = c_now / a["c"][k - 16] - 1 if k >= 16 else np.nan
            w = cp[-BB_LEN:]
            sd = np.nanstd(w)
            f["sc_bb_z"] = (c_now - np.nanmean(w)) / sd if sd > 0 else np.nan
            if rv_base is not None and k >= 31:
                cur = np.nanstd(lr[i, k - 30:k])
                base = np.nanmean(rv_base[k - 31:k - 1])
                f["sc_rv_ratio"] = cur / base if base > 0 else np.nan
            else:
                f["sc_rv_ratio"] = np.nan
            mv = np.nanmean(pv)
            f["sc_vol_spike"] = np.nanmean(pv[-5:]) / mv if mv > 0 else np.nan
            dd = np.diff(cp[-11:])
            f["sc_up_frac_10"] = float(np.mean(dd > 0)) if len(dd) else np.nan
            f["sc_prev_hi_atr"] = (c_now / dhigh[i - 1] - 1) / atr if atr else np.nan
            f["sc_prev_lo_atr"] = (c_now / dlow[i - 1] - 1) / atr if atr else np.nan
            f["sc_prev_close_atr"] = (c_now / prev_c - 1) / atr if atr else np.nan
            f["sc_gap_filled"] = float(lo <= prev_c <= hi)
            f["sc_pm_ret"], f["sc_pm_relvol"] = pm_ret, pm_relvol
            f["sc_prev_range_atr"] = prev_rng / atr if atr else np.nan
            f["sc_nr7"] = nr7
            f["sc_ret_5d"] = ret_5d
            f["sc_hi20_atr"] = (c_now / hi20 - 1) / atr if atr else np.nan
            f["sc_dom"] = dts.day
            f["sc_month_end"] = mend[i]
            f["sc_opex"] = float(is_opex(dts))
            row = {"symbol": sym, "date": d, "decision": dec, "gap_dir": float(np.sign(r_open)),
                   "sc_gap": op / prev_c - 1, "sc_ret_open": r_open,
                   "sc_ret_open_atr": r_open / atr if atr else np.nan,
                   "sc_ret_30": c_now / a["c"][k - 31] - 1 if k >= 31 and a["c"][k - 31] == a["c"][k - 31] else np.nan,
                   "sc_vwap_dist_atr": (c_now / vwap - 1) / atr if atr and vwap == vwap else np.nan,
                   "sc_range_pos": (c_now - lo) / (hi - lo) if hi > lo else np.nan,
                   "sc_range_atr": (hi - lo) / op / atr if atr else np.nan,
                   "sc_relvol": cumv[i][k - 1] / base_v[k - 1] if base_v is not None and base_v[k - 1] > 0 else np.nan,
                   "sc_atr_pct": atr, "sc_prev_ret": prev_ret, "sc_dow": pd.Timestamp(d).dayofweek,
                   "sc_minute": k, **f}
            if spy_open_ret is not None:
                row["sc_spy_ret_open"] = spy_open_ret.get((d, dec), np.nan)
            for h, mins in HOLD_MIN.items():
                if h in HOLDS[dec]:
                    ex = a["o"][k + mins]
                    row[f"out_{dec}_{h}"] = ex / entry - 1
            row[f"out_{dec}_eod"] = last_c / entry - 1
            out.append(row)
    return pd.DataFrame(out)


def _open_ret(minutes, sym):
    if sym not in minutes:
        return {}
    s = symbol_rows(sym, minutes[sym])
    if s.empty:
        return {}
    return {(d, dec): r for d, dec, r in zip(s["date"], s["decision"], s["sc_ret_open"])}


def build_scalp_table(minutes: Dict[str, pd.DataFrame], spy: str = "SPY", qqq: str = "QQQ") -> pd.DataFrame:
    """Rows for every symbol, plus the market's move so far: SPY and QQQ open->T returns
    (sc_spy_ret_open, sc_qqq_ret_open) and relative strength sc_rs_spy = own - SPY."""
    spy_ret = _open_ret(minutes, spy) or None
    qqq_ret = _open_ret(minutes, qqq)
    parts = [symbol_rows(sym, m, spy_ret) for sym, m in minutes.items()]
    parts = [p for p in parts if not p.empty]
    if not parts:
        return pd.DataFrame()
    df = pd.concat(parts, ignore_index=True)
    if "sc_spy_ret_open" in df:
        df["sc_rs_spy"] = df["sc_ret_open"] - df["sc_spy_ret_open"]
    keys = list(zip(df["date"], df["decision"]))
    df["sc_qqq_ret_open"] = [qqq_ret.get(x, np.nan) for x in keys]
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
