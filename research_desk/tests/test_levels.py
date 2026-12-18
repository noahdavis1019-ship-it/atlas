"""Discount-levels stage (levels.py): the buy zone is chosen before the open from levels
known at the prior close; a row exists only when the day's low trades through it; outcomes
are measured from the zone price. No network."""
from __future__ import annotations

import numpy as np
import pandas as pd

from research_desk import levels as LV, tree as T


def _daily(days=320, seed=0, sym="AAA"):
    rng = np.random.default_rng(seed)
    rows, c = [], 50.0
    for d in pd.bdate_range("2023-01-02", periods=days):
        o = c * (1 + rng.normal(0.0005, 0.006))
        c2 = o * (1 + rng.normal(0.0005, 0.012))
        h = max(o, c2) * (1 + abs(rng.normal(0, 0.006)))
        l = min(o, c2) * (1 - abs(rng.normal(0, 0.012)))
        rows.append({"symbol": sym, "date": d, "o": o, "h": h, "l": l, "c": c2, "v": 2e6})
        c = c2
    return pd.DataFrame(rows)


def test_zone_is_chosen_before_the_open():
    d = _daily()
    tab = LV.build_levels_table(d)
    assert len(tab) > 20
    row = tab.iloc[len(tab) // 2]
    # the zone depends only on levels and the open: moving the day's low further down or the
    # close anywhere leaves zone, count and every pre_/lv_ column alone
    d2 = d.copy()
    i = d2.index[(d2["symbol"] == row["symbol"]) & (d2["date"] == row["date"])][0]
    d2.loc[i, "l"] *= 0.97
    d2.loc[i, "c"] = d2.loc[i, "l"] * 1.001
    row2 = LV.build_levels_table(d2).set_index(["symbol", "date"]).loc[(row["symbol"], row["date"])]
    feats = [c for c in tab.columns if c.startswith(("pre_", "lv_"))]
    assert np.allclose(row[feats].astype(float), row2[feats].astype(float), equal_nan=True)


def test_fill_rule_and_outcomes():
    d = _daily()
    tab = LV.build_levels_table(d)
    day = d.set_index("date")
    for _, r in tab.head(15).iterrows():
        bar = day.loc[r["date"]]
        z = r["lv_zone"]
        assert z < bar["o"]  # a dip buy: the order rests below the open
        assert bar["l"] <= z * (1 - LV.FILL_THROUGH)  # filled only if price traded through
        assert np.isclose(r["out_dlimit_eod"], bar["c"] / z - 1)
        nxt = d[d["date"] > r["date"]].iloc[0]
        assert np.isclose(r["out_dlimit_d1"], nxt["c"] / z - 1)
        assert r["lv_n"] >= LV.MIN_CONFLUENCE
        assert 0 < r["lv_depth_atr"] <= LV.MAX_DEPTH_ATR


def test_levels_use_only_prior_sessions():
    d = _daily()
    lv = LV.level_matrix(d[d["symbol"] == "AAA"].reset_index(drop=True))
    d2 = d.copy()
    k = 200
    d2.loc[k:, ["h", "l", "c"]] *= 1.3  # session k onward changes
    lv2 = LV.level_matrix(d2[d2["symbol"] == "AAA"].reset_index(drop=True))
    assert np.allclose(lv[: k + 1], lv2[: k + 1], equal_nan=True)  # levels for day k use days < k


def test_seeds_and_net_returns():
    ids = {s["id"] for s in LV.seeds()}
    assert "L-dlimit-d5" in ids and "L-dlimit-eod" in ids
    df = pd.DataFrame({"out_dlimit_d5": [0.02], "gap_dir": [1]})
    assert np.isclose(T.net_returns(df, "long", "dlimit", "d5").iloc[0], 0.02 - 10 / 1e4)
