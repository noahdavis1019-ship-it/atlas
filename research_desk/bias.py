"""Stage 1, bias: what does a gap do over the next hours to weeks, from daily bars only?

Noah (2026-12-13): "start broader first before looking at 1min data, find a consistent
bias, then start to look for entries ... this can be for option accounts for swinging
trades as well". So every gap gets a row here whether or not its minute file exists
(the minute table covered ~half the gaps), and holds run out to 20 sessions: an
option swing is a stock swing with leverage, so the bias is measured on the stock.

Decisions (entry price):
  dopen  : the gap day's open (the gap itself is known; nothing else of the day is)
  dclose : the gap day's close (the day's action is known: d0_* features)
Holds: eod (dopen only), d1, d2, d5, d10, d20 = close k sessions after the gap day.

Outcome columns follow the tree's naming (out_<decision>_<hold>, xout_* SPY-adjusted),
so the same tree code, gates, validation and holdout judge bias nodes. They live in
their own tree file (config.BIAS_TREE_FILE) and table (config.DAILY_DISCOVERY).
"""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from research_desk import features as F
from research_desk.market import beta_used

# eod and 1-20 sessions: scalps out by the close, swings of one day to a month of options.
FWD = (1, 2, 5, 10, 20)
HOLDS = {k: F.HOLDS[k] for k in ("dopen", "dclose")}
assert HOLDS["dclose"] == tuple(f"d{k}" for k in FWD)


def build_daily_table(ev: pd.DataFrame, daily: pd.DataFrame, spy_close: Optional[pd.Series],
                      spy_open: Optional[pd.Series]) -> pd.DataFrame:
    """One row per event with pre_* (known at the open), d0_* (known at the gap day's close)
    and out_/xout_ outcomes from daily closes. spy_open: SPY daily opens; when missing,
    SPY's prior close stands in for its open (the SPY gap then counts in the market part)."""
    if ev.empty:
        return ev.copy()
    d = daily.sort_values(["symbol", "date"]).reset_index(drop=True)
    ctx = F.daily_context(d, spy_close=spy_close if spy_close is not None and len(spy_close) else None)
    ctx = ctx.drop(columns=[c for c in ctx.columns if c.startswith("_")])
    g = d.groupby("symbol", sort=False)
    for k in FWD:
        d[f"_c{k}"] = g["c"].shift(-k)
    d["_avgv20"] = g["v"].transform(lambda v: v.rolling(20).mean().shift())
    keep = ["symbol", "date", "o", "h", "l", "c", "v", "_avgv20"] + [f"_c{k}" for k in FWD]
    x = ev.merge(d[keep], on=["symbol", "date"], how="left").merge(ctx, on=["symbol", "date"], how="left")

    o = x["open"].astype(float)
    c0 = x["c"].astype(float)
    x["pre_gap_atr"] = x["gap_pct"].abs() / x["pre_atr_pct"]
    rng_ = (x["h"] - x["l"]).replace(0, np.nan)
    x["d0_close_pos"] = (c0 - x["l"]) / rng_
    x["d0_ret_oc_with_gap"] = (c0 / o - 1) * x["gap_dir"].replace(0, 1)
    x["d0_gap_held"] = (np.sign(c0 - x["prev_c"]) == x["gap_dir"]).astype(float)
    x["d0_relvol"] = x["v"] / x["_avgv20"]

    x["out_dopen_eod"] = c0 / o - 1
    for k in FWD:
        x[f"out_dopen_d{k}"] = x[f"_c{k}"] / o - 1
        x[f"out_dclose_d{k}"] = x[f"_c{k}"] / c0 - 1

    if spy_close is not None and len(spy_close):
        sc = spy_close.sort_index()
        sessions = sc.index
        so = spy_open.sort_index().reindex(sessions) if spy_open is not None and len(spy_open) else None
        pos = sessions.searchsorted(pd.to_datetime(x["date"]))
        ok = (pos < len(sessions)) & (sessions[np.minimum(pos, len(sessions) - 1)] == pd.to_datetime(x["date"]))
        scv = sc.to_numpy()

        def spy_at(off):
            p = pos + off
            v = np.where(ok & (p >= 0) & (p < len(scv)), scv[np.clip(p, 0, len(scv) - 1)], np.nan)
            return v

        s0 = spy_at(0)
        if so is not None:
            sov = so.to_numpy()
            s_open = np.where(ok, sov[np.minimum(pos, len(sov) - 1)], np.nan)
            s_open = np.where(np.isnan(s_open), spy_at(-1), s_open)
        else:
            s_open = spy_at(-1)
        beta = x["pre_beta"].map(beta_used) if "pre_beta" in x.columns else 1.0
        x["xout_dopen_eod"] = x["out_dopen_eod"] - beta * (s0 / s_open - 1)
        for k in FWD:
            sk = spy_at(k)
            x[f"xout_dopen_d{k}"] = x[f"out_dopen_d{k}"] - beta * (sk / s_open - 1)
            x[f"xout_dclose_d{k}"] = x[f"out_dclose_d{k}"] - beta * (sk / s0 - 1)

    drop = ["o", "h", "l", "c", "v", "_avgv20"] + [f"_c{k}" for k in FWD]
    return x.drop(columns=drop)


# Seeds: the plain bias of every entry x hold, with the gap. Splits find where it lives.
def seeds():
    out = []
    for dec, holds in HOLDS.items():
        for h in holds:
            out.append({"id": f"B-{dec}-{h}", "filter": "True", "side": "with_gap", "decision": dec,
                        "hold": h, "rationale": f"Baseline bias: all gaps, enter at the {dec[1:]}, "
                        f"exit {h}. Splits (gap_dir, trend, size, catalyst) look for a consistent edge."})
    return out
