"""Penny-stock stage: gap bias on $1-$5 names, daily bars, own table and tree.

Noah (2026-12-17): "swing trades ... focused on futures or options or penny stocks". The main
desk stops at $5 (config.PRICE_MIN) and $20M a day; this stage covers what that leaves out,
with its own rules:
- price: unadjusted prior close in [PENNY_PRICE_MIN, PENNY_PRICE_MAX);
- liquidity: 20-session mean dollar volume before the gap >= PENNY_MIN_DOLLAR_VOL;
- size: |gap| >= PENNY_GAP_MIN (a 3% move is an ordinary day for these names);
- costs: each row's estimated spread (Corwin-Schultz from the 20 prior sessions' highs and
  lows; no quotes needed) plus PENNY_SLIP_BPS, not the 10 bps large-cap figure.
Shorts under $5 are often unborrowable: the event desk leads with long setups and the head of
desk parks short nodes without a borrow source.
"""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from research_desk import bias, config
from research_desk import events as eventsmod

CS_DAYS = 20  # the desk's one-month window again
_K = 3 - 2 * np.sqrt(2)


def cs_spread(daily: pd.DataFrame) -> pd.DataFrame:
    """Corwin-Schultz (2012) high-low spread, mean over the CS_DAYS sessions before each
    date (shift: never the session itself). Negative two-day estimates count as 0."""
    out = []
    for s, x in daily.sort_values(["symbol", "date"]).groupby("symbol", sort=False):
        h, l = x["h"].astype(float).to_numpy(), x["l"].astype(float).to_numpy()
        with np.errstate(divide="ignore", invalid="ignore"):
            b1 = np.log(h / l) ** 2
            beta = b1 + np.roll(b1, -1)
            gamma = np.log(np.maximum(h, np.roll(h, -1)) / np.minimum(l, np.roll(l, -1))) ** 2
            alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / _K - np.sqrt(gamma / _K)
            sp = 2 * (np.exp(alpha) - 1) / (1 + np.exp(alpha))
        sp[-1] = np.nan  # the pair (t, t+1) needs tomorrow: the estimate for pair t is known after t+1
        sp = np.where(np.isfinite(sp), np.maximum(sp, 0.0), np.nan)
        # pair (t, t+1) is known at t+1's close: shift by 2 so date d uses pairs ending <= d-1
        ser = pd.Series(sp).shift(1).rolling(CS_DAYS, min_periods=CS_DAYS // 2).mean().shift(1)
        out.append(pd.DataFrame({"symbol": s, "date": x["date"].to_numpy(), "pre_cs_spread": ser.to_numpy()}))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["symbol", "date", "pre_cs_spread"])


def penny_events(daily: pd.DataFrame, splits: Optional[pd.DataFrame]) -> pd.DataFrame:
    from research_desk.build import raw_prev_close  # build imports this module lazily too
    if daily.empty:
        return pd.DataFrame()
    no_news = pd.DataFrame(columns=["symbol", "t", "headline"])
    ev = eventsmod.detect(daily, no_news)
    ev = ev[ev["gap_pct"].abs() >= config.PENNY_GAP_MIN]
    if ev.empty:
        return ev.reset_index(drop=True)
    d = daily.sort_values(["symbol", "date"])
    dv = (d["c"] * d["v"]).groupby(d["symbol"]).transform(lambda x: x.rolling(20).mean().shift())
    ev = ev.merge(d[["symbol", "date"]].assign(_dv20=dv.to_numpy()), on=["symbol", "date"], how="left")
    px = raw_prev_close(ev, splits)
    ok = ((ev["_dv20"] >= config.PENNY_MIN_DOLLAR_VOL) & (px >= config.PENNY_PRICE_MIN)
          & (px < config.PENNY_PRICE_MAX))
    return ev[ok.to_numpy()].drop(columns="_dv20").assign(pre_raw_price=px[ok.to_numpy()].to_numpy()).reset_index(drop=True)


def build_penny_table(ev: pd.DataFrame, daily: pd.DataFrame, spy_close: Optional[pd.Series],
                      spy_open: Optional[pd.Series]) -> pd.DataFrame:
    if ev.empty:
        return ev.copy()
    tab = bias.build_daily_table(ev, daily, spy_close, spy_open)
    tab = tab.merge(cs_spread(daily[daily["symbol"].isin(set(ev["symbol"]))]), on=["symbol", "date"], how="left")
    tab["cost_bps"] = 1e4 * tab["pre_cs_spread"].fillna(config.PENNY_SPREAD_FALLBACK) + config.PENNY_SLIP_BPS
    return tab


def seeds():
    out = []
    for dec, holds in bias.HOLDS.items():
        for h in holds:
            out.append({"id": f"N-{dec}-{h}", "filter": "True", "side": "with_gap", "decision": dec,
                        "hold": h, "rationale": f"Baseline penny-stock bias: $1-$5, >= $2M a day, "
                        f"|gap| >= 10%, enter at the {dec[1:]}, exit {h}. Long setups first (shorts "
                        "under $5 are often unborrowable); splits by direction, catalyst, spread."})
    return out
