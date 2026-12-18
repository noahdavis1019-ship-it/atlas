"""Discount-levels stage: buy dips into a confluence of support levels, daily bars.

Noah (2026-12-17): "a consistent bias we can use daily or for swing trades, or levels ...
found from confluences. I prefer it to be like discounts in the market, and place trades
from there." So, for every liquid stock and session:

1. Before the open, list support levels known at the prior close (or at the open itself),
   below the open and no deeper than MAX_DEPTH_ATR: prior low and close, 5-day low, EMA20,
   SMA50, SMA200, the 50% and 61.8% retracements of the 20-day swing, a broken 60-day high
   (breakout retest), and the round number under the prior close.
2. The zone is the level with the most other levels within CLUSTER_ATR of it (ties: the one
   nearest the open, which is touched first). A limit buy rests there.
3. A row exists only if the session's low trades through the zone by FILL_THROUGH (a limit
   order at a touched price is not always filled). Entry price = zone.
4. Outcomes: the session's close (eod) and the close 1/2/5/10 sessions later, from the zone.

Decision name "dlimit"; columns pre_* (daily context) and lv_* (the zone), known before the
order fills. The tree splits on confluence count, depth of the discount, trend and market.
"""
from __future__ import annotations

import warnings
from typing import List, Optional

import numpy as np
import pandas as pd

from research_desk import features as F

CLUSTER_ATR = 0.25    # a quarter of a day's range: one limit order covers both levels
MAX_DEPTH_ATR = 3.0   # deeper than three days' range below the open is a crash, not a discount
MIN_CONFLUENCE = 2    # at least two levels agree; single-level touches are not "confluence"
FILL_THROUGH = 0.0005  # 5 bps through the zone before a resting limit counts as filled
FWD = (1, 2, 5, 10)
HOLDS = ("eod",) + tuple(f"d{k}" for k in FWD)
LEVEL_NAMES = ("pdl", "pc_gap", "low5", "ema20", "sma50", "sma200", "fib50", "fib618",
               "brk60", "round")


def _round_step(p: np.ndarray) -> np.ndarray:
    """Quarter of the price's order of magnitude: $8 -> 0.25, $50 -> 2.5, $150 -> 25."""
    with np.errstate(divide="ignore", invalid="ignore"):
        return 10 ** np.floor(np.log10(p)) / 4


def level_matrix(x: pd.DataFrame) -> np.ndarray:
    """(sessions, len(LEVEL_NAMES)) support levels for one symbol's sorted daily bars. Row k
    uses sessions < k, plus session k's open (pc_gap exists only on a gap up)."""
    o, h, l, c = (x[k].astype(float) for k in ("o", "h", "l", "c"))
    hi20, lo20 = h.rolling(20).max().shift(), l.rolling(20).min().shift()
    pc = c.shift()
    brk = h.rolling(60).max().shift(11)            # a 60-day high as of ~2 weeks ago...
    brk = brk.where(pc > brk)                      # ...that price has since closed above
    step = _round_step(pc.to_numpy())
    cols = {
        "pdl": l.shift(),
        "pc_gap": pc.where(o > pc),                # gap fill: yesterday's close under a gap-up open
        "low5": l.rolling(5).min().shift(),
        "ema20": F._ema(c, 20).shift(),
        "sma50": c.rolling(50).mean().shift(),
        "sma200": c.rolling(200).mean().shift(),
        "fib50": hi20 - 0.5 * (hi20 - lo20),
        "fib618": hi20 - 0.618 * (hi20 - lo20),
        "brk60": brk,
        "round": pd.Series(np.floor(pc.to_numpy() / step) * step, index=x.index),
    }
    return np.column_stack([cols[k].to_numpy(dtype=float) for k in LEVEL_NAMES])


def _zones(lv: np.ndarray, o: np.ndarray, atr_px: np.ndarray):
    """Per session: zone price, confluence count, and a flag per level kind in the cluster."""
    below = (lv < o[:, None]) & (lv >= (o - MAX_DEPTH_ATR * atr_px)[:, None])
    v = np.where(below, lv, np.nan)
    near = np.abs(v[:, :, None] - v[:, None, :]) <= (CLUSTER_ATR * atr_px)[:, None, None]
    cnt = np.where(np.isnan(v), -1, near.sum(axis=2))     # count includes the level itself
    # best count; among ties the highest price (nearest the open, touched first)
    score = cnt + np.nan_to_num(v / o[:, None], nan=0.0) * 1e-3
    j = np.argmax(score, axis=1)
    rows = np.arange(len(o))
    n = cnt[rows, j]
    members = near[rows, j, :] & ~np.isnan(v)
    with warnings.catch_warnings():  # rows with no level below the open: all-NaN by design
        warnings.simplefilter("ignore", RuntimeWarning)
        zone = np.where(n > 0, np.nanmean(np.where(members, v, np.nan), axis=1), np.nan)
    return zone, n, members


def build_levels_table(daily: pd.DataFrame, spy_close: Optional[pd.Series] = None) -> pd.DataFrame:
    d = daily.sort_values(["symbol", "date"]).reset_index(drop=True)
    ctx = F.daily_context(d, spy_close=spy_close if spy_close is not None and len(spy_close) else None)
    ctx = ctx.drop(columns=[c for c in ctx.columns if c.startswith("_")])
    parts = []
    for sym, x in d.groupby("symbol", sort=False):
        x = x.reset_index(drop=True)
        if len(x) < 60:
            continue
        o = x["o"].to_numpy(float)
        cc = x["c"]
        tr = pd.concat([x["h"] - x["l"], (x["h"] - cc.shift()).abs(), (x["l"] - cc.shift()).abs()], axis=1).max(axis=1)
        atr_px = tr.rolling(14).mean().shift().to_numpy()
        lv = level_matrix(x)
        with np.errstate(invalid="ignore"):
            zone, n, members = _zones(lv, o, atr_px)
            filled = x["l"].to_numpy(float) <= zone * (1 - FILL_THROUGH)
        keep = filled & (n >= MIN_CONFLUENCE) & np.isfinite(atr_px)
        if not keep.any():
            continue
        idx = np.flatnonzero(keep)
        z = zone[idx]
        out = pd.DataFrame({"symbol": sym, "date": x["date"].to_numpy()[idx], "gap_dir": 1,
                            "lv_zone": z, "lv_n": n[idx],
                            "lv_depth_atr": (o[idx] - z) / atr_px[idx],
                            "lv_open_gap": o[idx] / cc.shift().to_numpy()[idx] - 1})
        for k, name in enumerate(LEVEL_NAMES):
            out[f"lv_has_{name}"] = members[idx, k].astype(float)
        close = cc.to_numpy(float)
        out["out_dlimit_eod"] = close[idx] / z - 1
        for k in FWD:
            fut = np.full(len(close), np.nan)
            fut[:-k] = close[k:]
            out[f"out_dlimit_d{k}"] = fut[idx] / z - 1
        # how far price went against the entry that session (descriptive, not a feature)
        out["mae_d0_atr"] = (x["l"].to_numpy(float)[idx] - z) / atr_px[idx]
        parts.append(out)
    if not parts:
        return pd.DataFrame()
    tab = pd.concat(parts, ignore_index=True)
    tab = tab.merge(ctx, on=["symbol", "date"], how="left")
    if spy_close is not None and len(spy_close):
        s = spy_close.sort_index()
        above = (s > s.rolling(50).mean()).astype(float).shift()  # known at the prior close
        tab["pre_spy_above_sma50"] = tab["date"].map(above)
    tab["pre_dow"] = pd.to_datetime(tab["date"]).dt.dayofweek
    return tab


def seeds() -> List[dict]:
    out = []
    for h in HOLDS:
        out.append({"id": f"L-dlimit-{h}", "filter": "True", "side": "long", "decision": "dlimit",
                    "hold": h, "rationale": "Baseline discount buy: a resting limit at the best "
                    "confluence of support levels below the open, filled when the dip trades "
                    f"through it, exit {h}. Splits (confluence count, depth, trend, market) look "
                    "for where buying the discount has a consistent edge."})
    return out
