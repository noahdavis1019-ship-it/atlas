"""Scalp stage table (scalp.py): features from bars closed by T, entry at T's bar open,
exits at T+h's bar open or the last regular close. No network."""
from __future__ import annotations

import numpy as np
import pandas as pd

from research_desk import scalp


def _minutes(days=8, seed=0, drift=0.0):
    rng = np.random.default_rng(seed)
    rows, px = [], 100.0
    for d in pd.bdate_range("2024-03-04", periods=days):
        for k in range(-30, 390):  # half an hour of premarket, then the regular session
            t = pd.Timestamp(d.date()).tz_localize("America/New_York") + pd.Timedelta(minutes=570 + k)
            o = px
            px = px * (1 + drift + rng.normal(0, 0.0005))
            rows.append({"t": t, "o": o, "h": max(o, px) * 1.0002, "l": min(o, px) * 0.9998, "c": px,
                         "v": 1000 + k % 7})
    return pd.DataFrame(rows)


def test_entry_exit_and_features_use_only_the_past():
    m = _minutes()
    tab = scalp.symbol_rows("AAA", m)
    reg = scalp.regular(m)
    row = tab[(tab["decision"] == "t1000")].iloc[-1]
    day = reg[reg["date"] == row["date"]].set_index("k")
    entry = day.loc[30, "o"]
    assert np.isclose(row["out_t1000_m15"], day.loc[45, "o"] / entry - 1)
    assert np.isclose(row["out_t1000_eod"], day.loc[389, "c"] / entry - 1)
    assert np.isclose(row["sc_ret_open"], day.loc[29, "c"] / day.loc[0, "o"] - 1)
    assert row["gap_dir"] == np.sign(row["sc_ret_open"])
    # changing every bar from 10:00 on leaves the features alone
    m2 = m.copy()
    tt = pd.to_datetime(m2["t"])
    later = (tt.dt.normalize().dt.tz_localize(None) == row["date"]) & (tt.dt.hour * 60 + tt.dt.minute >= 600)
    m2.loc[later, ["o", "h", "l", "c"]] *= 1.5
    m2.loc[later, "v"] *= 9
    row2 = scalp.symbol_rows("AAA", m2).query("decision == 't1000'").iloc[-1]
    feats = [c for c in tab.columns if c.startswith("sc_")]
    assert np.allclose(row[feats].astype(float), row2[feats].astype(float), equal_nan=True)


def test_no_hold_runs_past_the_close():
    assert scalp.HOLDS["t1530"] == ("m15", "eod")
    assert all(scalp.DECISIONS[d] + scalp.HOLD_MIN[h] < 390 for d, hs in scalp.HOLDS.items()
               for h in hs if h != "eod")


def test_table_adds_spy_move_and_seeds_cover_every_decision():
    tab = scalp.build_scalp_table({"SPY": _minutes(seed=1), "AAA": _minutes(seed=2)})
    a = tab[tab["symbol"] == "AAA"]
    s = tab[tab["symbol"] == "SPY"].set_index(["date", "decision"])["sc_ret_open"]
    j = a.set_index(["date", "decision"])["sc_spy_ret_open"]
    assert np.allclose(j, s.loc[j.index])
    ids = {x["id"] for x in scalp.seeds()}
    assert {f"S-{d}-eod" for d in scalp.DECISIONS} <= ids
