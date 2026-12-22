"""FINRA short-interest screen (pre-registered 0fed0bb): decile choice, excess vs EW universe, period t."""
from __future__ import annotations

import numpy as np
import pandas as pd

from research_desk import shortint_screen as ss


def _panel():
    # two periods, 10 names each; name 9 has the highest dtc and si change in both periods
    rows = []
    for p, d in enumerate(pd.to_datetime(["2024-01-02", "2024-11-04"])):
        for i in range(10):
            rows.append({"entry": d, "symbol": f"S{i}", "ev_dtc": float(i), "ev_si_chg_pct": float(i),
                         "pre_ret20": 0.01 if i == 9 else -0.01, "xout_dclose_d10": 0.01 * (i - 4.5) * (-1 if i == 9 else 1)})
    return pd.DataFrame(rows)


def test_p1_shorts_the_top_decile_against_the_equal_weight_universe_net_of_cost():
    out = ss.cell(_panel(), "P1")
    # name 9: r = -0.045, universe mean = (sum of 0.01*(i-4.5) for i<9 - 0.045)/10 = (-0.045 - 0.045)/10
    univ = (sum(0.01 * (i - 4.5) for i in range(9)) - 0.045) / 10
    exp = -(-0.045 - univ) - ss.COST
    assert out["n"] == 2 and out["periods"] == 2
    assert np.isclose(out["mean"], exp) and out["hit"] == 1.0


def test_t2_is_long_and_needs_a_positive_20_day_run():
    p = _panel()
    p.loc[(p.symbol == "S9") & (p.entry == p.entry.min()), "pre_ret20"] = -0.01
    out = ss.cell(p, "T2")
    assert out["n"] == 1 and out["periods"] == 1


def test_period_t_uses_one_value_per_period():
    x = pd.Series([0.01, 0.03, -0.01, 0.02])
    assert np.isclose(ss.period_t(x), x.mean() / (x.std(ddof=1) / 2))
