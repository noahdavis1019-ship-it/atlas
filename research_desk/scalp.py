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


# ---------------------------------------------------------------- wider signal set
# Every window below is a textbook default (named in the comment) rather than a tuned value,
# so the tree, not the feature code, decides which matter.
STOCH_LEN = 14   # Lane's %K
CCI_LEN = 20     # Lambert's CCI
AROON_LEN = 25   # Chande's Aroon
ER_LEN = 30      # Kaufman efficiency over the last half hour
VR_Q = 5         # variance ratio of 5-minute vs 1-minute returns (Lo-MacKinlay)
POC_BINS = 20    # volume-profile bins for the point of control
HIST_DAYS = 20   # own-history window: the desk's one-month window again
GAP_Z_DAYS = 60  # gap z-score over about three months of gaps
FH_END = 60      # first hour 09:30-10:30 (bars k 0..59), the first-hour -> rest-of-day link
LUNCH = (120, 240)  # 11:30-13:30, the midday lull; its range is known from the 14:00 decision on


def _ewm(c: np.ndarray, n: int) -> np.ndarray:
    """Causal EMA (adjust=False) along a 1-D array; NaN until the first value."""
    return pd.Series(c).ewm(span=n, adjust=False, ignore_na=True).mean().to_numpy()


def _rsi_n(c: np.ndarray, n: int) -> float:
    c = c[~np.isnan(c)]
    if len(c) < n + 1:
        return np.nan
    d = np.diff(c[-(n + 1):])
    up, dn = d[d > 0].sum(), -d[d < 0].sum()
    return 50.0 if up + dn == 0 else float(100 * up / (up + dn))


def _five(a: dict, k: int):
    """5-minute bars completed by T: o/h/l/c arrays of length k // 5."""
    n = k // 5
    if n == 0:
        return None
    sl = lambda x: x[:n * 5].reshape(n, 5)
    return {"o": sl(a["o"])[:, 0], "h": np.nanmax(sl(a["h"]), axis=1),
            "l": np.nanmin(sl(a["l"]), axis=1), "c": sl(a["c"])[:, -1]}


def day_arrays(a: dict) -> dict:
    """Whole-session running arrays that are causal at every index (value at j uses bars <= j)."""
    typ = (a["h"] + a["l"] + a["c"]) / 3
    v = np.nan_to_num(a["v"])
    cv = np.cumsum(v)
    vwap = np.where(cv > 0, np.cumsum(np.nan_to_num(typ) * v) / np.where(cv > 0, cv, 1), np.nan)
    c = a["c"]
    return {"vwap": vwap, "ema20": _ewm(c, 20), "ema50": _ewm(c, 50),
            "sma20": pd.Series(c).rolling(20, min_periods=20).mean().to_numpy()}


def minute_extras(a: dict, k: int, da: dict, op: float, atr: float) -> dict:
    """Signals from bars that closed by T (indices < k)."""
    f = {}
    c, h, l, v = a["c"][:k], a["h"][:k], a["l"][:k], a["v"][:k]
    c_now = c[-1]
    A = atr if atr and atr == atr else np.nan
    n_atr = lambda x: x / op / A
    ret = lambda j: c_now / c[-1 - j] - 1 if k > j and c[-1 - j] == c[-1 - j] else np.nan
    f["sc_ret_1"], f["sc_ret_60"] = ret(1), ret(60)
    f["sc_rsi7"] = _rsi_n(c, 7)
    fv = _five(a, k)
    f["sc_rsi2_5m"] = _rsi_n(fv["c"], 2) if fv is not None else np.nan  # Connors RSI(2)
    hh, ll = np.nanmax(h[-STOCH_LEN:]), np.nanmin(l[-STOCH_LEN:])
    f["sc_stoch14"] = 100 * (c_now - ll) / (hh - ll) if hh > ll else np.nan
    if fv is not None and len(fv["c"]) >= STOCH_LEN:
        h5, l5 = np.nanmax(fv["h"][-STOCH_LEN:]), np.nanmin(fv["l"][-STOCH_LEN:])
        f["sc_stoch14_5m"] = 100 * (fv["c"][-1] - l5) / (h5 - l5) if h5 > l5 else np.nan
    else:
        f["sc_stoch14_5m"] = np.nan
    if fv is not None and len(fv["c"]) >= 26:  # MACD 12/26/9 on 5-minute closes
        macd = _ewm(fv["c"], 12) - _ewm(fv["c"], 26)
        f["sc_macd_5m_atr"] = n_atr(macd[-1])
        f["sc_macd_hist_5m_atr"] = n_atr(macd[-1] - _ewm(macd, 9)[-1])
    else:
        f["sc_macd_5m_atr"] = f["sc_macd_hist_5m_atr"] = np.nan
    f["sc_ema20_dist_atr"] = n_atr(c_now - da["ema20"][k - 1]) if k >= 20 else np.nan
    f["sc_ema50_dist_atr"] = n_atr(c_now - da["ema50"][k - 1]) if k >= 50 else np.nan
    f["sc_sma20_slope_atr"] = n_atr(da["sma20"][k - 1] - da["sma20"][k - 6]) if k >= 25 else np.nan
    f["sc_roc10_5m"] = (fv["c"][-1] / fv["c"][-11] - 1) if fv is not None and len(fv["c"]) >= 11 else np.nan
    tp = (h[-CCI_LEN:] + l[-CCI_LEN:] + c[-CCI_LEN:]) / 3
    md = np.nanmean(np.abs(tp - np.nanmean(tp)))
    f["sc_cci20"] = (tp[-1] - np.nanmean(tp)) / (0.015 * md) if k >= CCI_LEN and md > 0 else np.nan
    if k >= AROON_LEN:
        hw, lw = h[-AROON_LEN:], l[-AROON_LEN:]
        up = 100 * (AROON_LEN - 1 - (AROON_LEN - 1 - np.nanargmax(hw))) / (AROON_LEN - 1)
        dn = 100 * (AROON_LEN - 1 - (AROON_LEN - 1 - np.nanargmin(lw))) / (AROON_LEN - 1)
        f["sc_aroon_osc25"] = up - dn
    else:
        f["sc_aroon_osc25"] = np.nan
    w = c[-BB_LEN:]
    f["sc_bb_width_atr"] = n_atr(4 * np.nanstd(w)) if k >= BB_LEN else np.nan
    vw = da["vwap"]
    f["sc_vwap_slope_atr"] = n_atr(vw[k - 1] - vw[k - 16]) if k >= 16 else np.nan
    above = c > vw[:k]
    f["sc_vwap_crosses"] = float(np.sum(above[1:] != above[:-1]))
    f["sc_time_above_vwap"] = float(np.mean(above))
    ih, il = int(np.nanargmax(h)), int(np.nanargmin(l))
    f["sc_hod_age"], f["sc_lod_age"] = float(k - 1 - ih), float(k - 1 - il)
    f["sc_new_hod_5"], f["sc_new_lod_5"] = float(k - 1 - ih < 5), float(k - 1 - il < 5)
    f["sc_dist_hod_atr"] = n_atr(c_now - h[ih])
    f["sc_dist_lod_atr"] = n_atr(c_now - l[il])
    f["sc_open_drive_atr"] = n_atr(c[4] - op) if k >= 5 else np.nan
    f["sc_first_bar_atr"] = n_atr(c[0] - op)
    for n, nm in ((5, "or5"), (60, "or60")):
        if k > n:
            oh, ol = np.nanmax(h[:n]), np.nanmin(l[:n])
            f[f"sc_{nm}_pos"] = (c_now - ol) / (oh - ol) if oh > ol else np.nan
        else:
            f[f"sc_{nm}_pos"] = np.nan
    f["sc_drawup_atr"] = n_atr(h[ih] - op)
    f["sc_drawdown_atr"] = n_atr(l[il] - op)
    ok = ~np.isnan(c)
    if ok.sum() >= 10:
        x = np.arange(k)[ok]
        b, a0 = np.polyfit(x, c[ok], 1)
        fit = a0 + b * x
        ss = np.sum((c[ok] - c[ok].mean()) ** 2)
        f["sc_trend_r2"] = float(1 - np.sum((c[ok] - fit) ** 2) / ss) if ss > 0 else np.nan
        f["sc_trend_slope_atr"] = n_atr(b * 30)  # per half hour
    else:
        f["sc_trend_r2"] = f["sc_trend_slope_atr"] = np.nan
    if k > ER_LEN:
        path = np.nansum(np.abs(np.diff(c[-ER_LEN - 1:])))
        f["sc_eff_ratio30"] = abs(c_now - c[-ER_LEN - 1]) / path if path > 0 else np.nan
    else:
        f["sc_eff_ratio30"] = np.nan
    r = np.diff(np.log(c))
    r = r[~np.isnan(r)]
    if len(r) >= 10 and np.std(r) > 0:
        f["sc_autocorr_1m"] = float(np.corrcoef(r[:-1], r[1:])[0, 1]) if np.std(r[:-1]) > 0 and np.std(r[1:]) > 0 else np.nan
        f["sc_skew_1m"] = float(pd.Series(r).skew())
        f["sc_max_bar_atr"] = float(np.max(np.abs(r))) / A
    else:
        f["sc_autocorr_1m"] = f["sc_skew_1m"] = f["sc_max_bar_atr"] = np.nan
    if len(r) >= 2 * VR_Q and np.var(r) > 0:
        rq = np.diff(np.log(c[ok][::VR_Q]))
        f["sc_variance_ratio5"] = float(np.var(rq) / (VR_Q * np.var(r))) if len(rq) >= 2 else np.nan
    else:
        f["sc_variance_ratio5"] = np.nan
    sg = np.sign(np.diff(c))
    run = 0
    for x in sg[::-1]:
        if x == 0 or np.isnan(x) or (run and np.sign(run) != x):
            break
        run += x
    f["sc_consec"] = float(run)
    if fv is not None:
        o5, h5, l5, c5 = fv["o"][-1], fv["h"][-1], fv["l"][-1], fv["c"][-1]
        rg = h5 - l5
        f["sc_body_5m"] = (c5 - o5) / rg if rg > 0 else np.nan
        f["sc_upper_wick_5m"] = (h5 - max(o5, c5)) / rg if rg > 0 else np.nan
        f["sc_lower_wick_5m"] = (min(o5, c5) - l5) / rg if rg > 0 else np.nan
    else:
        f["sc_body_5m"] = f["sc_upper_wick_5m"] = f["sc_lower_wick_5m"] = np.nan
    f["sc_vol_trend"] = (np.nansum(v[-15:]) / np.nansum(v[-30:-15])
                         if k >= 30 and np.nansum(v[-30:-15]) > 0 else np.nan)
    dc = np.diff(c, prepend=op)
    tv = np.nansum(v)
    f["sc_obv_frac"] = float(np.nansum(np.sign(dc) * v) / tv) if tv > 0 else np.nan
    upv, dnv = np.nansum(v[dc > 0]), np.nansum(v[dc < 0])
    f["sc_updown_vol"] = float(np.log((upv + 1) / (dnv + 1)))
    if tv > 0 and np.nanmax(c) > np.nanmin(c):
        hist, edges = np.histogram(c[ok], bins=POC_BINS, weights=np.nan_to_num(v[ok]))
        poc = (edges[np.argmax(hist)] + edges[np.argmax(hist) + 1]) / 2
        f["sc_poc_dist_atr"] = n_atr(c_now - poc)
    else:
        f["sc_poc_dist_atr"] = np.nan
    rng = (np.nanmax(h) - np.nanmin(l)) / op
    f["sc_range_exp_ratio"] = rng / (A * np.sqrt(k / SESSION_MIN))  # range so far vs a random walk's share
    return f


def calendar_flags(dates) -> List[dict]:
    """Per session: month, quarter end, turn of month, holiday neighbours, day after opex,
    triple witching. Uses the session list itself, so a holiday is a missing weekday."""
    ds = [pd.Timestamp(d) for d in dates]
    me = month_end_flags(ds)
    out = []
    for i, d in enumerate(ds):
        prev_d = ds[i - 1] if i else None
        next_d = ds[i + 1] if i + 1 < len(ds) else None
        gap_after = len(pd.bdate_range(d, next_d)) - 2 if next_d is not None else 0
        gap_before = len(pd.bdate_range(prev_d, d)) - 2 if prev_d is not None else 0
        first = i == 0 or ds[i - 1].month != d.month
        tom = 0
        if first:
            tom = 1
        elif i >= 1:
            j = i
            while j > 0 and ds[j - 1].month == d.month:
                j -= 1
            tom = int(i - j < 3)  # first three sessions of the month
        out.append({"sc_month": d.month,
                    "sc_quarter_end": float(me[i] and d.month in (3, 6, 9, 12)),
                    "sc_turn_of_month": float(tom or me[i]),
                    "sc_pre_holiday": float(gap_after > 0), "sc_post_holiday": float(gap_before > 0),
                    "sc_day_after_opex": float(prev_d is not None and is_opex(prev_d)),
                    "sc_triple_witching": float(is_opex(d) and d.month in (3, 6, 9, 12))})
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
    dopen = np.array([a["o"][0] for _, a in days])
    dvol = np.array([np.nansum(a["v"]) for _, a in days])
    ddv = np.array([np.nansum(a["c"] * a["v"]) for _, a in days])
    dret = np.concatenate([[np.nan], dclose[1:] / dclose[:-1] - 1])
    cal = calendar_flags(dates)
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
        da = day_arrays(a)
        P = i - 1  # the prior session; everything below uses sessions <= P
        lo_i = lambda n: max(0, i - n)
        df_ = {}
        df_["sc_log_adv"] = float(np.log(np.nanmean(ddv[lo_i(RELVOL_DAYS):i]) + 1))
        atr5 = np.nanmean(drange[lo_i(5):i])
        atr20 = np.nanmean(drange[lo_i(20):i])
        df_["sc_atr5_atr20"] = atr5 / atr20 if i >= 20 and atr20 > 0 else np.nan
        po, ph, pl, pc = dopen[P], dhigh[P], dlow[P], dclose[P]
        gk = 0.5 * np.log(ph / pl) ** 2 - (2 * np.log(2) - 1) * np.log(pc / po) ** 2  # Garman-Klass
        df_["sc_gk_prev_atr"] = np.sqrt(max(gk, 0)) / atr if atr else np.nan
        df_["sc_prev_close_pos"] = (pc - pl) / (ph - pl) if ph > pl else np.nan
        df_["sc_prev_body"] = (pc - po) / (ph - pl) if ph > pl else np.nan
        df_["sc_prev_gap"] = po / dclose[P - 1] - 1 if P >= 1 else np.nan
        df_["sc_ret_20d"] = pc / dclose[P - 20] - 1 if P >= 20 else np.nan
        df_["sc_ret_60d"] = pc / dclose[P - 60] - 1 if P >= 60 else np.nan
        sma20d = np.nanmean(dclose[i - 20:i]) if i >= 20 else np.nan
        sma50d = np.nanmean(dclose[i - 50:i]) if i >= 50 else np.nan
        df_["sc_sma20d_atr"] = (op / sma20d - 1) / atr if atr and sma20d == sma20d else np.nan
        df_["sc_sma50d_atr"] = (op / sma50d - 1) / atr if atr and sma50d == sma50d else np.nan
        df_["sc_lo20_atr"] = (op / np.nanmin(dlow[lo_i(HI_DAYS):i]) - 1) / atr if atr else np.nan
        df_["sc_rsi14_d"] = _rsi_n(dclose[:i], 14)
        df_["sc_prev_inside"] = float(P >= 1 and ph <= dhigh[P - 1] and pl >= dlow[P - 1])
        st = 0
        for x in np.sign(dret[1:i])[::-1]:
            if x == 0 or np.isnan(x) or (st and np.sign(st) != x):
                break
            st += x
        df_["sc_streak_d"] = float(st)
        base_dv = np.nanmean(dvol[lo_i(RELVOL_DAYS + 1):P]) if P >= 5 else np.nan
        df_["sc_prev_relvol_d"] = dvol[P] / base_dv if base_dv and base_dv == base_dv else np.nan
        gap = op / prev_c - 1
        df_["sc_gap_atr"] = gap / atr if atr else np.nan
        df_["sc_gap_vs_prev_range"] = gap / prev_rng if prev_rng else np.nan
        if d in pm_by and len(pm_by[d][0]):
            pmc = pm_by[d][0]
            df_["sc_pm_range_atr"] = (np.nanmax(pmc) - np.nanmin(pmc)) / prev_c / atr if atr else np.nan
            df_["sc_pm_hi_atr"] = (op / np.nanmax(pmc) - 1) / atr if atr else np.nan
            df_["sc_pm_lo_atr"] = (op / np.nanmin(pmc) - 1) / atr if atr else np.nan
        else:
            df_["sc_pm_range_atr"] = df_["sc_pm_hi_atr"] = df_["sc_pm_lo_atr"] = np.nan
        df_.update(cal[i])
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
            f.update(df_)
            f.update(minute_extras(a, k, da, op, atr))
            # first-hour return, defined from 10:30 on (at t1030 it equals sc_ret_open)
            fh_c = a["c"][FH_END - 1]
            f["sc_fh_ret"] = fh_c / op - 1 if k >= FH_END and fh_c == fh_c else np.nan
            # lunch range (11:30-13:30) and where the price sits against it, from 13:30 on
            if k >= LUNCH[1]:
                lh, ll = np.nanmax(a["h"][LUNCH[0]:LUNCH[1]]), np.nanmin(a["l"][LUNCH[0]:LUNCH[1]])
                ok = bool(atr) and lh == lh and ll == ll
                f["sc_lunch_range_atr"] = (lh - ll) / op / atr if ok else np.nan
                f["sc_lunch_hi_atr"] = (c_now / lh - 1) / atr if ok else np.nan
                f["sc_lunch_lo_atr"] = (c_now / ll - 1) / atr if ok else np.nan
            else:
                f["sc_lunch_range_atr"] = f["sc_lunch_hi_atr"] = f["sc_lunch_lo_atr"] = np.nan
            f["sc_relvol_30"] = ((cumv[i][k - 1] - cumv[i][k - 31]) / (base_v[k - 1] - base_v[k - 31])
                                 if base_v is not None and k >= 31 and base_v[k - 1] > base_v[k - 31] else np.nan)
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
    return add_cross_features(df, minutes, spy)


MARKET_COLS = {"sc_ret_30": "sc_spy_ret_30", "sc_vwap_dist_atr": "sc_spy_vwap_dist_atr",
               "sc_range_pos": "sc_spy_range_pos", "sc_gap": "sc_spy_gap", "sc_rsi14": "sc_spy_rsi14",
               "sc_ret_5d": "sc_spy_ret_5d"}


# Stock -> sector ETF for the scalp names (2026-12-18, hard-coded until the swing desk's SIC map
# lands). SPDR sector by GICS, except semiconductors -> SMH: semis move with each other more than
# with the rest of XLK. V, MA and COIN sit in Financials since the 2023 GICS change.
SECTOR = {"AAPL": "XLK", "MSFT": "XLK", "ORCL": "XLK", "CRM": "XLK", "PLTR": "XLK",
          "NVDA": "SMH", "AMD": "SMH", "AVGO": "SMH", "MU": "SMH",
          "AMZN": "XLY", "TSLA": "XLY", "HD": "XLY",
          "META": "XLC", "GOOGL": "XLC", "NFLX": "XLC",
          "JPM": "XLF", "BAC": "XLF", "V": "XLF", "MA": "XLF", "COIN": "XLF",
          "XOM": "XLE", "LLY": "XLV", "UNH": "XLV", "COST": "XLP", "WMT": "XLP", "BA": "XLI"}
# rates, gold and oil, as possible leaders of the index (cross-asset tells); 15 and 30 minutes
# cover the 5-15 minute lags the desk wants to test with an m15/m30 hold.
CROSS_ASSETS = ("TLT", "GLD", "USO")


def _sym_values(df: pd.DataFrame, sym: str, cols: Dict[str, str]) -> pd.DataFrame:
    """One symbol's columns at each (date, decision), renamed; empty if the symbol is absent."""
    k = ["date", "decision"]
    s = df.loc[df["symbol"] == sym, k + [c for c in cols if c in df]]
    return s.rename(columns=cols)


def add_sector_and_cross_asset(df: pd.DataFrame) -> pd.DataFrame:
    """Sector ETF move on each stock row (sc_sec_ret_open, sc_sec_ret_30, and the name's
    relative strength to it), and TLT/GLD/USO moves on every row (market-level, so the SPY
    rows carry them). All are values at T of other names' rows for the same (date, decision)."""
    k = ["date", "decision"]
    secs = sorted(set(SECTOR.values()))
    sec = df.loc[df["symbol"].isin(secs), k + ["symbol", "sc_ret_open", "sc_ret_30"]].rename(
        columns={"symbol": "_sec", "sc_ret_open": "sc_sec_ret_open", "sc_ret_30": "sc_sec_ret_30"})
    df = df.assign(_sec=df["symbol"].map(SECTOR)).merge(sec, on=k + ["_sec"], how="left")
    df["sc_rs_sec"] = df["sc_ret_open"] - df["sc_sec_ret_open"]
    df["sc_rs_sec_30"] = df["sc_ret_30"] - df["sc_sec_ret_30"]
    for a in CROSS_ASSETS:
        cols = {"sc_ret_15": f"sc_{a.lower()}_ret_15", "sc_ret_30": f"sc_{a.lower()}_ret_30"}
        df = df.merge(_sym_values(df, a, cols), on=k, how="left")
        for c in cols.values():
            if c not in df:
                df[c] = np.nan
    return df.drop(columns="_sec")


def add_cross_features(df: pd.DataFrame, minutes: Dict[str, pd.DataFrame], spy: str = "SPY") -> pd.DataFrame:
    """Signals that need other names or the name's own earlier sessions. All are keyed on
    (date, decision) values known at T, or on earlier sessions only (shift(1))."""
    k = ["date", "decision"]
    iwm = _open_ret(minutes, "IWM")
    df["sc_iwm_ret_open"] = [iwm.get(x, np.nan) for x in zip(df["date"], df["decision"])]
    sp = df[df["symbol"] == spy]
    if len(sp):
        m = sp[k + list(MARKET_COLS)].rename(columns=MARKET_COLS)
        df = df.merge(m, on=k, how="left")
        if "sc_ret_30" in df:
            df["sc_rs_spy_30"] = df["sc_ret_30"] - df["sc_spy_ret_30"]
    else:
        for c in list(MARKET_COLS.values()) + ["sc_rs_spy_30"]:
            df[c] = np.nan
    df["sc_qqq_spy_spread"] = df["sc_qqq_ret_open"] - df.get("sc_spy_ret_open", np.nan)
    df = add_sector_and_cross_asset(df)
    # cross-section at T: share of names up since the open, own rank by move and by volume
    g = df.groupby(k)
    df["sc_breadth"] = g["sc_ret_open"].transform(lambda x: float((x > 0).mean()))
    df["sc_xs_rank_ret_open"] = g["sc_ret_open"].rank(pct=True)
    df["sc_xs_rank_relvol"] = g["sc_relvol"].rank(pct=True)
    # 20-day beta to SPY from prior-day returns (sc_prev_ret is yesterday's, known at the open)
    dd = df.drop_duplicates(["symbol", "date"])[["symbol", "date", "sc_prev_ret"]]
    spr = dd[dd["symbol"] == spy].set_index("date")["sc_prev_ret"]
    dd = dd.assign(m=dd["date"].map(spr)).sort_values(["symbol", "date"])

    def beta(x):
        cov = x["sc_prev_ret"].rolling(HIST_DAYS, min_periods=10).cov(x["m"])
        var = x["m"].rolling(HIST_DAYS, min_periods=10).var()
        return cov / var
    dd["sc_beta_20d"] = dd.groupby("symbol", group_keys=False).apply(beta)
    df = df.merge(dd[["symbol", "date", "sc_beta_20d"]], on=["symbol", "date"], how="left")
    # own history at this decision: did the move so far keep going on earlier days?
    df = df.sort_values(["symbol", "decision", "date"]).reset_index(drop=True)
    y = np.full(len(df), np.nan)
    for dec in DECISIONS:
        col = f"out_{dec}_eod"
        if col in df:
            sel = (df["decision"] == dec).to_numpy()
            y[sel] = (df.loc[sel, "gap_dir"] * df.loc[sel, col]).to_numpy()
    df["_y"] = y
    gs = df.groupby(["symbol", "decision"])
    past = lambda s, f: s.shift(1).rolling(HIST_DAYS, min_periods=10).agg(f)
    df["sc_hist_mom_eod"] = gs["_y"].transform(lambda s: past(s, "mean"))
    df["sc_hist_cont_prob"] = gs["_y"].transform(lambda s: past((s > 0).astype(float).where(s.notna()), "mean"))
    mu = gs["sc_ret_open"].transform(lambda s: past(s, "mean"))
    sd = gs["sc_ret_open"].transform(lambda s: past(s, "std"))
    df["sc_ret_open_z"] = (df["sc_ret_open"] - mu) / sd.where(sd > 0)
    gmu = gs["sc_gap"].transform(lambda s: s.shift(1).rolling(GAP_Z_DAYS, min_periods=20).mean())
    gsd = gs["sc_gap"].transform(lambda s: s.shift(1).rolling(GAP_Z_DAYS, min_periods=20).std())
    df["sc_gap_z"] = (df["sc_gap"] - gmu) / gsd.where(gsd > 0)
    return df.drop(columns="_y")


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
