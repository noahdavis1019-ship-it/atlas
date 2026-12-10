"""Date-clustered t: trades on the same session share the market's day, so they are not
independent. The gate uses the clustered t."""
from __future__ import annotations

import numpy as np
import pandas as pd

from research_desk import config, tree as T


def test_clustered_t_shrinks_when_trades_bunch_on_few_days():
    # 60 trades on 3 days; each day's trades move together.
    dates = np.repeat(pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"]), 20)
    day_move = np.repeat([0.02, -0.005, 0.01], 20)
    x = pd.Series(day_move + np.tile(np.linspace(-0.001, 0.001, 20), 3))
    s = T.stats(x, dates=pd.Series(dates))
    assert s["days"] == 3
    assert s["t"] > 5             # the naive t treats 60 trades as independent
    assert s["t_day"] < 2         # three independent days do not prove much


def test_clustered_t_close_to_naive_when_one_trade_per_day():
    rng = np.random.default_rng(0)
    x = pd.Series(rng.normal(0.002, 0.01, 200))
    d = pd.Series(pd.bdate_range("2024-01-01", periods=200))
    s = T.stats(x, dates=d)
    assert abs(s["t_day"] - s["t"]) < 0.1 * abs(s["t"]) + 0.05


def test_gate_uses_clustered_t():
    base = {"n": 60, "mean_bps": 50.0, "t": 6.0, "t_day": 1.2}
    res = {"node": base, "control": {"n": 600, "mean_bps": 1.0},
           "half1": {"mean_bps": 10.0}, "half2": {"mean_bps": 10.0}}
    assert T.discovery_status(res) == "pruned"
    res["node"] = {**base, "t_day": 2.5}
    assert T.discovery_status(res) == "promising"


def test_measure_reports_days(monkeypatch):
    df = pd.DataFrame({"date": pd.to_datetime(["2024-01-02"] * 3 + ["2024-01-03"] * 3),
                       "gap_dir": [1] * 6, "out_open_eod": [0.01, 0.012, 0.011, 0.02, 0.019, 0.021]})
    node = {"filter": "True", "side": "with_gap", "decision": "open", "hold": "eod"}
    r = T.measure(node, df, None)
    assert r["node"]["days"] == 2 and "t_day" in r["node"]
