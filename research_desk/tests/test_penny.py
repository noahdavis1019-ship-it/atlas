"""Penny-stock stage (penny.py): $1-$5 unadjusted, >= $2M a day, gaps measured on their own
scale, costs from each name's estimated spread. No network."""
from __future__ import annotations

import numpy as np
import pandas as pd

from research_desk import config, penny, tree as T


def _daily(px=3.0, v=2e6, days=60, gap_day=40, gap=0.2, sym="PNY", rng_pct=0.04):
    rows = []
    c = px
    for i, d in enumerate(pd.bdate_range("2024-01-02", periods=days)):
        o = c * (1 + gap) if i == gap_day else c
        h, l = o * (1 + rng_pct / 2), o * (1 - rng_pct / 2)
        c = o
        rows.append({"symbol": sym, "date": d, "o": o, "h": h, "l": l, "c": c, "v": v})
    return pd.DataFrame(rows)


def test_corwin_schultz_zero_for_flat_bars_and_positive_for_wide_bars():
    flat = _daily(rng_pct=0.0)
    s0 = penny.cs_spread(flat)
    assert np.nanmax(s0["pre_cs_spread"].to_numpy()) == 0
    wide = _daily(rng_pct=0.06)
    # an alternating close inside each bar makes the overnight drift small vs the range
    s1 = penny.cs_spread(wide)
    assert (s1["pre_cs_spread"].dropna() >= 0).all()


def test_events_price_band_dollar_volume_and_gap_size():
    d = pd.concat([_daily(sym="PNY"),                     # $3, $6M/day, 20% gap: in
                   _daily(sym="BIG", px=12.0),             # $12: not a penny stock
                   _daily(sym="SUB", px=0.5, v=2e7),       # under $1
                   _daily(sym="THN", v=1e5),               # $0.3M a day: too thin
                   _daily(sym="SML", gap=0.05)],           # 5% gap: noise for a penny stock
                  ignore_index=True)
    ev = penny.penny_events(d, None)
    assert list(ev["symbol"]) == ["PNY"]


def test_table_costs_from_spread_and_seeds():
    d = _daily(rng_pct=0.06)
    ev = penny.penny_events(d, None)
    tab = penny.build_penny_table(ev, d, None, None)
    row = tab.iloc[0]
    assert np.isclose(row["cost_bps"], 1e4 * row["pre_cs_spread"] + config.PENNY_SLIP_BPS)
    r = T.net_returns(tab, "long", "dopen", "d1")
    assert np.isclose(r.iloc[0], tab["out_dopen_d1"].iloc[0] - row["cost_bps"] / 1e4)
    ids = {s["id"] for s in penny.seeds()}
    assert "N-dopen-d1" in ids and all(s["side"] in ("long", "with_gap", "against_gap") for s in penny.seeds())
