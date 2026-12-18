"""Features and outcomes per event, at three decision points.

Decision points (what is known, and the price outcomes are measured from):
  open  : known before 09:30 of the event session. Price = first regular 1m open.
  or15  : known at 09:45 (first 15 minutes done). Price = close of the 09:44 bar.
  close : known at 16:00 of the event session. Price = event session daily close.

Every feature column is prefixed by the earliest decision point that may use it:
  pre_*  usable at open, or15, close
  or15_* usable at or15, close
  day_*  usable at close only
The evaluator refuses a filter that uses a column not yet known at the node's
decision point, so a node cannot peek at the future by accident.

Pullback decisions pb_<level> (one per entry level in LEVELS):
  From 09:45 to 15:00, wait for price to come back to a level on the far side of
  the gap (support under a gap up, resistance over a gap down) and fill there.
  Known at the decision: pre_* and or15_* only. Holds: eod (exit at the close),
  eods (same with a stop STOP_ATR x daily ATR beyond the fill), d1, d2, d5.
  A level already on the wrong side of price at 09:45 gives no trade (NaN).

Outcome columns: out_<decision>_<hold>, raw (unsigned) returns.
  holds 1030 and eod exist for decisions open and or15; d1, d2, d5 for all.
"""
from __future__ import annotations

from typing import Dict, Optional

import numpy as np
import pandas as pd

from research_desk import config

NY = "America/New_York"

# Pullback entry levels. Each is on the far side of the gap (support under a gap up,
# resistance over a gap down). Dynamic levels move bar by bar; the value used for a
# bar is the one known at the end of the PREVIOUS bar.
LEVELS = (
    "vwap",        # session VWAP from 09:30 (dynamic)
    "ema9_5m",     # 9-period EMA of completed 5-minute closes (dynamic)
    "or15",        # opening-range low (gap up) / high (gap down)
    "gap50",       # halfway between the prior close and the open
    "prev_ext",    # prior session high (gap up) / low (gap down)
    "pm_ext",      # premarket high (gap up) / low (gap down)
    "poc",         # prior session volume-profile point of control
    "va_edge",     # prior session value-area high (gap up) / low (gap down)
    "delta_prev",  # price where buyers (gap up) / sellers (gap down) were most one-sided, prior session + premarket
    "delta_or15",  # same, from the first 15 minutes of the event session
)

FEATURE_PREFIX_ALLOWED = {
    "open": ("pre_",),
    "or15": ("pre_", "or15_"),
    "close": ("pre_", "or15_", "day_"),
    **{f"pb_{lv}": ("pre_", "or15_") for lv in LEVELS},
    # Stage 1 (bias.py), daily bars: at the gap day's open only pre_*; at its close d0_*.
    "dopen": ("pre_",),
    "evopen": ("pre_", "ev_", "family"),  # catalyst_stage.py: which filing it is and its details, known at acceptance
    # Scalp stage (scalp.py): every decision time sees only sc_* (bars closed by T).
    **{d: ("sc_",) for d in ("t0945", "t1000", "t1030", "t1100", "t1400", "t1500", "t1530")},
    "dclose": ("pre_", "d0_"),
    # levels.py: a resting limit at a confluence zone chosen before the open
    "dlimit": ("pre_", "lv_"),
}
HOLDS = {"open": ("1030", "eod", "d1", "d2", "d5"),
         "or15": ("1030", "eod", "d1", "d2", "d5"),
         "close": ("d1", "d2", "d5"),
         **{f"pb_{lv}": ("eod", "eods", "d1", "d2", "d5") for lv in LEVELS},
         # d10 / d20: option swings (Noah 2026-12-13), measured on the stock.
         "dopen": ("eod", "d1", "d2", "d5", "d10", "d20"),
         "dclose": ("d1", "d2", "d5", "d10", "d20"),
         # scalp.py: minutes after the decision, or the close; none runs past 16:00
         "t0945": ("m15", "m30", "m60", "eod"), "t1000": ("m15", "m30", "m60", "eod"),
         "t1030": ("m15", "m30", "m60", "eod"), "t1100": ("m15", "m30", "m60", "eod"),
         "t1400": ("m15", "m30", "m60", "eod"), "t1500": ("m15", "m30", "eod"),
         "t1530": ("m15", "eod"),
         "dlimit": ("eod", "d1", "d2", "d5", "d10"),
         "evopen": ("eod", "d1", "d2", "d5", "d10")}
# Event-table columns known at the open, usable by every node.
# web_cat: catalyst checked on the web by the research loop (published before the open).
# earn_8k: SEC 8-K Item 2.02 accepted between the prior close and the open (earnings.py).
# sector / sic: the company's SEC industry code (secmeta.py), known before any session. Caveat: it
# is the issuer's current SIC, not point in time; companies rarely change it (2026-12-18).
BASE_COLUMNS = {"gap_pct", "gap_dir", "news_cat", "news_n", "web_cat", "earn_8k", "sector", "sic", "symbol", "date"}


def _ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()


# ---------------------------------------------------------------- daily context
# BETA_WINDOW = 120 sessions (~6 months): long enough that one earnings jump does not
# dominate the estimate, short enough to follow a stock whose risk has changed.
BETA_WINDOW = 120


def daily_context(daily: pd.DataFrame, spy_close: Optional[pd.Series] = None) -> pd.DataFrame:
    """Per (symbol, date): pre-open daily features from sessions BEFORE date only.

    spy_close: SPY daily closes indexed by date; adds pre_beta (see market.py)."""
    d = daily.sort_values(["symbol", "date"]).copy()
    spy_r = spy_close.sort_index().pct_change() if spy_close is not None else None
    out = []
    for sym, x in d.groupby("symbol", sort=False):
        c, h, l, v = x["c"], x["h"], x["l"], x["v"]
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        ema20, ema50 = _ema(c, 20), _ema(c, 50)
        f = pd.DataFrame({
            "symbol": sym,
            "date": x["date"],
            # all shifted by one session: the value as of the prior close
            "pre_atr_pct": (tr.rolling(14).mean() / c).shift(),
            "pre_ret5": (c / c.shift(5) - 1).shift(),
            "pre_ret20": (c / c.shift(20) - 1).shift(),
            "pre_above_ema20": (c > ema20).astype(float).shift(),
            "pre_above_ema50": (c > ema50).astype(float).shift(),
            "pre_ema20_vs_50": (ema20 / ema50 - 1).shift(),
            "pre_ema20_slope5": (ema20 / ema20.shift(5) - 1).shift(),
            "pre_dist_hi252": (c / h.rolling(252, min_periods=120).max() - 1).shift(),
            "pre_avgvol20": v.rolling(20).mean().shift(),
            "pre_prev_range_pct": ((h - l) / c).shift(),
            "pre_prev_close_pos": ((c - l) / (h - l).replace(0, np.nan)).shift(),
        })
        if spy_r is not None:
            sr = spy_r.reindex(x["date"]).to_numpy()
            r = c.pct_change().to_numpy()
            rs, ss = pd.Series(r), pd.Series(sr)
            cov = rs.rolling(BETA_WINDOW, min_periods=60).cov(ss)
            var = ss.rolling(BETA_WINDOW, min_periods=60).var()
            f["pre_beta"] = (cov / var).shift().to_numpy()
        # daily outcomes: closes of the next sessions (filled per event later)
        for k in (1, 2, 5):
            f[f"_c_fwd{k}"] = c.shift(-k).values
        f["_c"] = c.values
        f["_h"], f["_l"], f["_v"] = h.values, l.values, v.values
        out.append(f)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


# --------------------------------------------------------------- hourly context
def hourly_trend_at(hourly_sym: pd.DataFrame, cutoff: pd.Timestamp) -> Dict[str, float]:
    """1h and 4h trend from bars that ENDED at or before cutoff (tz NY)."""
    res = {"pre_h1_ema_spread": np.nan, "pre_h4_ema_spread": np.nan, "pre_h1_ret10": np.nan}
    if hourly_sym is None or hourly_sym.empty:
        return res  # no hourly file (non-S&P names): unknown, not zero
    hb = hourly_sym[hourly_sym["t"] + pd.Timedelta(hours=1) <= cutoff]
    if len(hb) >= 50:
        c = hb["c"].reset_index(drop=True)
        res["pre_h1_ema_spread"] = float(_ema(c, 20).iloc[-1] / _ema(c, 50).iloc[-1] - 1)
        res["pre_h1_ret10"] = float(c.iloc[-1] / c.iloc[-11] - 1)
    h4 = (hb.set_index("t")["c"].resample("4h", origin="start_day").last().dropna())
    # The last 4h bucket may hold fewer than four bars, but every bar in it ended
    # at or before cutoff, so it carries no future information.
    if len(h4) >= 20:
        res["pre_h4_ema_spread"] = float(_ema(h4, 10).iloc[-1] / _ema(h4, 20).iloc[-1] - 1)
    return res


# --------------------------------------------------------------- volume profile
def volume_profile(m: pd.DataFrame, bins: int = 50, value_area: float = 0.70) -> Optional[Dict[str, float]]:
    """POC / VAH / VAL from 1m bars (price = bar vwap if present, else close)."""
    if m.empty or m["v"].sum() <= 0:
        return None
    px = m["vw"].where(m["vw"].notna() & (m["vw"] > 0), m["c"]).to_numpy(float)
    vol = m["v"].to_numpy(float)
    lo, hi = float(m["l"].min()), float(m["h"].max())
    if hi <= lo:
        return {"poc": lo, "vah": hi, "val": lo}
    edges = np.linspace(lo, hi, bins + 1)
    idx = np.clip(np.searchsorted(edges, px, side="right") - 1, 0, bins - 1)
    hist = np.bincount(idx, weights=vol, minlength=bins)
    poc_i = int(hist.argmax())
    lo_i = hi_i = poc_i
    total, acc = hist.sum(), hist[poc_i]
    while acc < value_area * total and (lo_i > 0 or hi_i < bins - 1):
        down = hist[lo_i - 1] if lo_i > 0 else -1
        up = hist[hi_i + 1] if hi_i < bins - 1 else -1
        if up >= down:
            hi_i += 1
            acc += hist[hi_i]
        else:
            lo_i -= 1
            acc += hist[lo_i]
    mid = (edges[:-1] + edges[1:]) / 2
    return {"poc": float(mid[poc_i]), "vah": float(edges[hi_i + 1]), "val": float(edges[lo_i])}


# ------------------------------------------------------------- volume delta
def _signed_volume(m: pd.DataFrame) -> np.ndarray:
    """Buy-minus-sell volume estimated per 1m bar: volume x sign(close - open).

    Alpaca bars carry no buy/sell split; a bar that closed up is counted as buying.
    Coarse, but consistent across the whole table."""
    return m["v"].to_numpy(float) * np.sign(m["c"].to_numpy(float) - m["o"].to_numpy(float))


def delta_ratio(m: pd.DataFrame) -> float:
    v = float(m["v"].sum())
    return float(_signed_volume(m).sum()) / v if v > 0 else np.nan


def delta_level(m: pd.DataFrame, direction: int, bins: int = 50) -> float:
    """Price bin where signed volume was most one-sided in `direction` (+1 buyers, -1 sellers)."""
    if m.empty or m["v"].sum() <= 0:
        return np.nan
    px = m["vw"].where(m["vw"].notna() & (m["vw"] > 0), m["c"]).to_numpy(float)
    lo, hi = float(m["l"].min()), float(m["h"].max())
    if hi <= lo:
        return np.nan
    edges = np.linspace(lo, hi, bins + 1)
    idx = np.clip(np.searchsorted(edges, px, side="right") - 1, 0, bins - 1)
    hist = np.bincount(idx, weights=_signed_volume(m) * direction, minlength=bins)
    i = int(hist.argmax())
    return float((edges[i] + edges[i + 1]) / 2) if hist[i] > 0 else np.nan


# ------------------------------------------------------------ pullback entries
def _pullback(reg: pd.DataFrame, level: pd.Series, gap_dir: int, p0: float,
              stop_dist: float, day_c: float) -> Dict[str, float]:
    """One pullback trade. level: per-bar level value known BEFORE that bar (index aligned to reg).

    Valid only if the level is on the far side of price at 09:45 (p0). Fill at the level,
    or at the bar open if the bar opened through it. Stop checked from the fill bar on
    (conservative: a fill bar whose range also reaches the stop counts as stopped)."""
    out = {"entry": np.nan, "eod": np.nan, "eods": np.nan, "dist": np.nan, "t": pd.NaT, "ts": pd.NaT}
    mins = reg["t"].dt.hour * 60 + reg["t"].dt.minute
    scan = reg[(mins >= config.PB_SCAN_START_MIN) & (mins < config.PB_SCAN_END_MIN)]
    if scan.empty:
        return out
    l0 = level.loc[scan.index[0]]
    if np.isnan(l0) or np.isnan(p0) or gap_dir * (p0 - l0) <= 0:
        return out
    out["dist"] = gap_dir * (p0 - l0) / p0
    lv = level.loc[scan.index].to_numpy(float)
    o, h, l = (scan[k].to_numpy(float) for k in ("o", "h", "l"))
    touched = (l <= lv) if gap_dir > 0 else (h >= lv)
    touched &= ~np.isnan(lv)
    if not touched.any():
        return out
    i = int(np.argmax(touched))
    fill = min(o[i], lv[i]) if gap_dir > 0 else max(o[i], lv[i])
    out["entry"] = fill
    out["t"] = scan["t"].iloc[i]
    out["eod"] = day_c / fill - 1
    if stop_dist and not np.isnan(stop_dist):
        stop = fill - gap_dir * stop_dist
        rest = reg.loc[scan.index[i]:]
        hitm = (rest["l"] <= stop) if gap_dir > 0 else (rest["h"] >= stop)
        out["eods"] = (stop / fill - 1) if hitm.any() else out["eod"]
        if hitm.any():
            out["ts"] = rest.loc[hitm.idxmax(), "t"]
    return out


def _level_series(reg: pd.DataFrame, static: Dict[str, float]) -> Dict[str, pd.Series]:
    """Per-bar level values known before each bar."""
    pv = reg["vw"].where(reg["vw"].notna() & (reg["vw"] > 0), reg["c"]) * reg["v"]
    vwap = (pv.cumsum() / reg["v"].cumsum().replace(0, np.nan)).shift(1)
    b5 = _resample(reg, "5min")
    e5 = _ema(b5["c"], 9)
    avail = pd.DataFrame({"t": b5.index + pd.Timedelta(minutes=5), "ema": e5.to_numpy()})
    # A 5m bar's EMA is usable from the first 1m bar that starts at/after the 5m bar's end.
    ema = pd.merge_asof(reg[["t"]].reset_index(), avail, on="t", direction="backward").set_index("index")["ema"]
    out = {"vwap": vwap, "ema9_5m": ema}
    for k, v in static.items():
        out[k] = pd.Series(v, index=reg.index, dtype=float)
    return out


# ---------------------------------------------------------------- minute block
def _regular(m: pd.DataFrame, day) -> pd.DataFrame:
    t = m["t"]
    mins = t.dt.hour * 60 + t.dt.minute
    return m[(t.dt.date == day) & (mins >= 570) & (mins < 960)]


def _premarket(m: pd.DataFrame, day) -> pd.DataFrame:
    t = m["t"]
    mins = t.dt.hour * 60 + t.dt.minute
    return m[(t.dt.date == day) & (mins < 570)]


def _resample(x: pd.DataFrame, rule: str) -> pd.DataFrame:
    r = x.set_index("t").resample(rule, origin="start_day", offset="30min")
    return pd.DataFrame({"o": r["o"].first(), "h": r["h"].max(), "l": r["l"].min(),
                         "c": r["c"].last(), "v": r["v"].sum()}).dropna()


def robust_open(reg: pd.DataFrame) -> float:
    """The session's first print, unless it sits more than config.OPEN_PRINT_TOL from the
    first minute's VWAP; then that VWAP (a bad print, not a price anyone could trade)."""
    o0 = float(reg["o"].iloc[0])
    vw0 = float(reg["vw"].iloc[0]) if "vw" in reg.columns and reg["vw"].iloc[0] == reg["vw"].iloc[0] else np.nan
    if np.isnan(vw0) or vw0 <= 0 or abs(o0 / vw0 - 1) <= config.OPEN_PRINT_TOL:
        return o0
    return vw0


def repair_open(ev: pd.Series, reg: pd.DataFrame) -> Dict:
    """Open, gap_pct and gap_dir from robust_open; still_gap says whether it is still a
    config.GAP_MIN gap (a gap made only by a bad print is not an event)."""
    o = robust_open(reg)
    g = o / float(ev["prev_c"]) - 1
    return {"open": o, "gap_pct": g, "gap_dir": int(np.sign(g)) or 1,
            "repaired": o != float(reg["o"].iloc[0]), "still_gap": abs(g) >= config.GAP_MIN}


def minute_features(m: pd.DataFrame, ev: pd.Series) -> Optional[Dict[str, float]]:
    """m: 1m bars (tz NY) covering prev session + event session, extended hours included."""
    day, prev_day = ev["date"].date(), ev["prev_date"].date()
    reg, prev_reg = _regular(m, day), _regular(m, prev_day)
    if len(reg) < 30 or len(prev_reg) < 30:
        return None
    f: Dict[str, float] = {}
    prev_c, gap_dir = float(ev["prev_c"]), int(ev["gap_dir"]) or 1

    # ---- pre-open
    vp = volume_profile(prev_reg)
    entry_open = robust_open(reg)
    if vp:
        width = max(vp["vah"] - vp["val"], 1e-9)
        # In percent of price, not value-area widths: a quiet prior day has a tiny
        # value area, and dividing by it produces meaningless extremes.
        f["pre_open_vs_poc_pct"] = (entry_open - vp["poc"]) / prev_c
        f["pre_open_above_vah"] = float(entry_open > vp["vah"])
        f["pre_open_below_val"] = float(entry_open < vp["val"])
        f["pre_va_width_pct"] = width / prev_c
    pm = _premarket(m, day)
    prev_vol = float(prev_reg["v"].sum())
    f["pre_pm_vol_ratio"] = float(pm["v"].sum()) / prev_vol if prev_vol > 0 else np.nan
    f["pre_pm_ret"] = float(pm["c"].iloc[-1]) / prev_c - 1 if len(pm) else np.nan
    f["pre_prev_last30_ret"] = float(prev_reg["c"].iloc[-1] / prev_reg["c"].iloc[-30] - 1)
    f["pre_prev_delta_ratio"] = delta_ratio(prev_reg)
    f["pre_pm_delta_ratio"] = delta_ratio(pm) if len(pm) else np.nan

    # ---- first 15 minutes
    first = reg[reg["t"].dt.hour * 60 + reg["t"].dt.minute < 585]
    prev_first = prev_reg[prev_reg["t"].dt.hour * 60 + prev_reg["t"].dt.minute < 585]
    if len(first) >= 10:
        entry_or15 = float(first["c"].iloc[-1])
        pv = (first["c"] * first["v"]).sum() / max(first["v"].sum(), 1)
        f["or15_ret"] = entry_or15 / entry_open - 1
        f["or15_ret_with_gap"] = gap_dir * f["or15_ret"]
        f["or15_range_pct"] = float(first["h"].max() - first["l"].min()) / entry_open
        f["or15_close_pos"] = float((entry_or15 - first["l"].min()) / max(first["h"].max() - first["l"].min(), 1e-9))
        f["or15_vs_vwap"] = entry_or15 / pv - 1
        f["or15_gap_filled"] = float(first["l"].min() <= prev_c) if gap_dir > 0 else float(first["h"].max() >= prev_c)
        f["or15_relvol_prev"] = float(first["v"].sum()) / max(float(prev_first["v"].sum()), 1)
        f["or15_up_bar_frac_1m"] = float((first["c"] > first["o"]).mean())
        b3 = _resample(first, "3min")
        b5 = _resample(first, "5min")
        f["or15_higher_highs_3m"] = float((b3["h"].diff() > 0).sum()) if len(b3) > 1 else np.nan
        f["or15_up_bar_frac_5m"] = float((b5["c"] > b5["o"]).mean()) if len(b5) else np.nan
        f["or15_delta_ratio"] = delta_ratio(first)
        f["or15_delta_with_gap"] = gap_dir * f["or15_delta_ratio"]
    else:
        entry_or15 = np.nan

    # ---- full session (known at close)
    day_c = float(reg["c"].iloc[-1])
    dv = (reg["c"] * reg["v"]).sum() / max(reg["v"].sum(), 1)
    f["day_ret_oc"] = day_c / entry_open - 1
    f["day_ret_oc_with_gap"] = gap_dir * f["day_ret_oc"]
    f["day_close_pos"] = float((day_c - reg["l"].min()) / max(reg["h"].max() - reg["l"].min(), 1e-9))
    f["day_close_vs_vwap"] = day_c / dv - 1
    f["day_gap_held"] = float(np.sign(day_c - prev_c) == gap_dir)
    f["day_last60_ret"] = float(reg["c"].iloc[-1] / reg["c"].iloc[-60] - 1) if len(reg) >= 60 else np.nan
    f["day_vol"] = float(reg["v"].sum())
    f["day_delta_ratio"] = delta_ratio(reg)

    # ---- pullback entries (decision pb_<level>, known: pre_ and or15_)
    prev_side = prev_reg["h"].max() if gap_dir > 0 else prev_reg["l"].min()
    pm_side = (pm["h"].max() if gap_dir > 0 else pm["l"].min()) if len(pm) else np.nan
    static = {
        "or15": (first["l"].min() if gap_dir > 0 else first["h"].max()) if len(first) >= 10 else np.nan,
        "gap50": (prev_c + entry_open) / 2,
        "prev_ext": float(prev_side),
        "pm_ext": float(pm_side),
        "poc": vp["poc"] if vp else np.nan,
        "va_edge": (vp["vah"] if gap_dir > 0 else vp["val"]) if vp else np.nan,
        "delta_prev": delta_level(pd.concat([prev_reg, pm]), gap_dir),
        "delta_or15": delta_level(first, gap_dir) if len(first) >= 10 else np.nan,
    }
    atr = ev.get("pre_atr_pct", np.nan)
    stop_dist = config.STOP_ATR * float(atr) * prev_c if atr is not None and not pd.isna(atr) else np.nan
    series = _level_series(reg, static)
    for lv in LEVELS:
        r = _pullback(reg, series[lv], gap_dir, entry_or15, stop_dist, day_c)
        f[f"_entry_pb_{lv}"] = r["entry"]
        f[f"_t_pb_{lv}"], f[f"_ts_pb_{lv}"] = r["t"], r["ts"]  # for the SPY adjustment
        f[f"out_pb_{lv}_eod"] = r["eod"]
        f[f"out_pb_{lv}_eods"] = r["eods"]
        f[f"or15_pb_{lv}_dist"] = r["dist"]

    # ---- intraday outcomes
    def px_at(hhmm: int) -> float:
        mins = reg["t"].dt.hour * 60 + reg["t"].dt.minute
        x = reg[mins < hhmm]
        return float(x["c"].iloc[-1]) if len(x) else np.nan

    p1030 = px_at(630)
    f["out_open_1030"] = p1030 / entry_open - 1
    f["out_open_eod"] = day_c / entry_open - 1
    f["out_open_mfe_up"] = float(reg["h"].max()) / entry_open - 1
    f["out_open_mfe_dn"] = float(reg["l"].min()) / entry_open - 1
    if not np.isnan(entry_or15):
        after = reg[reg["t"].dt.hour * 60 + reg["t"].dt.minute >= 585]
        f["out_or15_1030"] = p1030 / entry_or15 - 1
        f["out_or15_eod"] = day_c / entry_or15 - 1
        f["out_or15_mfe_up"] = float(after["h"].max()) / entry_or15 - 1 if len(after) else np.nan
        f["out_or15_mfe_dn"] = float(after["l"].min()) / entry_or15 - 1 if len(after) else np.nan
    f["_entry_open"], f["_entry_or15"] = entry_open, entry_or15
    f["_t_open"] = reg["t"].iloc[0]
    return f


def daily_outcomes(row: pd.Series) -> Dict[str, float]:
    """d1/d2/d5 outcomes for each decision, from daily closes after the event session."""
    out: Dict[str, float] = {}
    entries = {"open": row.get("_entry_open"), "or15": row.get("_entry_or15"), "close": row.get("_c"),
               **{f"pb_{lv}": row.get(f"_entry_pb_{lv}") for lv in LEVELS}}
    for k in (1, 2, 5):
        fwd = row.get(f"_c_fwd{k}")
        for name, px in entries.items():
            out[f"out_{name}_d{k}"] = (fwd / px - 1) if (px and fwd and not np.isnan(px) and not np.isnan(fwd)) else np.nan
    if row.get("pre_avgvol20") and row.get("day_vol"):
        out["day_relvol20"] = row["day_vol"] / row["pre_avgvol20"]
    return out


def allowed_columns(decision: str, columns) -> set:
    pref = FEATURE_PREFIX_ALLOWED[decision]
    return {c for c in columns if c.startswith(pref)} | BASE_COLUMNS
