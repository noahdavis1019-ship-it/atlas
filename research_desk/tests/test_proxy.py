"""Futures-proxy stage (proxy.py): every session of the 9 ETF proxies, raw outcomes,
per-contract costs. No network."""
from __future__ import annotations

import numpy as np
import pandas as pd

from research_desk import config, proxy, tree as T


def _daily(syms=("SPY", "QQQ", "GLD", "AAA"), days=300, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for j, s in enumerate(syms):
        px = 100.0 + 10 * j
        for d in pd.bdate_range("2023-01-02", periods=days):
            o = px * (1 + rng.normal(0, 0.004))
            c = o * (1 + rng.normal(0, 0.01))
            rows.append({"symbol": s, "date": d, "o": o, "h": max(o, c) * 1.003, "l": min(o, c) * 0.997,
                         "c": c, "v": 1e6})
            px = c
    return pd.DataFrame(rows)


def test_one_row_per_session_raw_outcomes_and_costs():
    d = _daily()
    tab = proxy.build_proxy_table(d)
    assert set(tab["symbol"]) == {"SPY", "QQQ", "GLD"}  # AAA is not a proxy
    assert (tab.groupby("symbol").size() == 299).all()  # every session after the first
    assert not [c for c in tab.columns if c.startswith("xout_")]
    g = tab[tab["symbol"] == "GLD"].iloc[50]
    day = d[(d["symbol"] == "GLD")].reset_index(drop=True)
    i = day.index[day["date"] == g["date"]][0]
    assert np.isclose(g["gap_pct"], day.loc[i, "o"] / day.loc[i - 1, "c"] - 1)
    assert np.isclose(g["out_dopen_d1"], day.loc[i + 1, "c"] / day.loc[i, "o"] - 1)
    assert g["pre_group"] == "metal"
    assert np.isclose(g["cost_bps"], config.FUTURES_COST_BPS["GLD"])


def test_cross_asset_gap_and_new_pre_columns():
    tab = proxy.build_proxy_table(_daily())
    k = ["date"]
    spy = tab[tab["symbol"] == "SPY"].set_index("date")
    gld = tab[tab["symbol"] == "GLD"].set_index("date")
    qqq = tab[tab["symbol"] == "QQQ"].set_index("date")
    assert np.allclose(gld["pre_spy_gap"], spy.loc[gld.index, "gap_pct"])
    assert np.allclose(spy["pre_spy_gap"], qqq.loc[spy.index, "gap_pct"])  # SPY uses QQQ's
    for c in ("pre_ret1", "pre_dist_lo252", "pre_rv5_vs_rv20", "pre_corr_spy60", "pre_dow", "pre_gap_atr"):
        assert c in tab.columns, c


def test_pre_columns_do_not_see_the_session():
    d = _daily()
    tab = proxy.build_proxy_table(d)
    day = tab["date"].sort_values().unique()[200]
    d2 = d.copy()
    later = d2["date"] >= day
    d2.loc[later, ["h", "c"]] *= 1.2  # the day's own high/close and everything after change
    tab2 = proxy.build_proxy_table(d2)
    a = tab[tab["date"] == day].set_index("symbol")
    b = tab2[tab2["date"] == day].set_index("symbol")
    pre = [c for c in tab.columns if c.startswith("pre_") and c != "pre_group"]
    assert np.allclose(a[pre].astype(float), b.loc[a.index, pre].astype(float), equal_nan=True)


def test_costs_per_row():
    df = pd.DataFrame({"out_dopen_d1": [0.01, 0.01], "gap_dir": [1, 1], "cost_bps": [1.0, 5.0]})
    r = T.net_returns(df, "long", "dopen", "d1")
    assert np.allclose(r, [0.01 - 1e-4, 0.01 - 5e-4])


def test_seeds_and_stage():
    ids = {s["id"] for s in proxy.seeds()}
    assert "P-dopen-d1" in ids and "P-dclose-d20" in ids
