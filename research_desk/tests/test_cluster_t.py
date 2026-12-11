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


def test_split_reports_ex_crash_numbers():
    # A slice that only works in the 2025-03/04 crash shows a big full mean and ~0 outside it.
    dates = pd.to_datetime(["2024-05-01", "2024-06-03", "2024-07-01", "2025-04-08"] * 30)
    feat = [0.1, 0.2, 0.3, 0.9] * 30
    out = [0.0, 0.0, 0.0, 0.05] * 30
    df = pd.DataFrame({"symbol": "A", "date": dates, "gap_dir": 1, "or15_x": feat, "out_or15_eod": out})
    tree = {"nodes": [{"id": "N", "filter": "True", "side": "with_gap", "decision": "or15", "hold": "eod",
                       "parent": None, "status": "pruned", "results": {}}], "scans": 0}
    rows = T.split(tree, df, "N")
    top = [r for r in rows if r["feature"] == "or15_x"][-1]
    assert "ex_crash_bps" in top and "ex_crash_t_day" in top
    hi = [r for r in rows if r["feature"] == "or15_x" and r["mean_bps"] > 100][0]
    # the top tercile also holds the 0.3 rows (outside the crash, return 0): only those remain
    assert hi["ex_crash_n"] == 30 and hi["ex_crash_bps"] <= 0 < hi["mean_bps"]


def _res(ex):
    return {"node": {"n": 60, "mean_bps": 50.0, "t": 6.0, "t_day": 2.5}, "control": {"n": 600, "mean_bps": 1.0},
            "half1": {"mean_bps": 10.0}, "half2": {"mean_bps": 10.0}, "ex_crash": ex}


def test_gate_requires_edge_outside_the_crash():
    assert T.discovery_status(_res({"n": 50, "mean_bps": 5.0, "t": 0.8, "t_day": 0.6})) == "pruned"
    assert T.discovery_status(_res({"n": 50, "mean_bps": -3.0, "t": 2.5, "t_day": 2.1})) == "pruned"
    assert T.discovery_status(_res({"n": 50, "mean_bps": 40.0, "t": 4.0, "t_day": 2.1})) == "promising"


def test_measure_reports_ex_crash():
    dates = pd.to_datetime(["2024-05-01", "2025-04-08"] * 3)
    df = pd.DataFrame({"date": dates, "gap_dir": 1, "out_open_eod": [0.01, 0.05] * 3})
    r = T.measure({"filter": "True", "side": "with_gap", "decision": "open", "hold": "eod"}, df, None)
    assert r["ex_crash"]["n"] == 3


def test_rules_change_regrades_past_discovery_nodes(monkeypatch):
    # A node validated under older rules is re-measured on discovery when RULES changes;
    # if it no longer passes, it is pruned and its later results are kept as superseded.
    dates = pd.to_datetime(["2025-04-08"] * 40 + ["2024-06-03", "2024-06-04"] * 20)
    df = pd.DataFrame({"symbol": "A", "date": dates, "gap_dir": 1,
                       "out_open_eod": [0.05] * 40 + [0.0, -0.001] * 20})
    node = {"id": "N", "parent": None, "filter": "True", "side": "with_gap", "decision": "open",
            "hold": "eod", "status": "validated", "rationale": "", "results": {}}
    node["results"] = {"spec_hash": T.spec_hash(node), "rules": "old",
                       "discovery": {"node": {"n": 80}}, "validation": {"node": {"n": 20, "mean_bps": 5.0}}}
    after = {"id": "M", "parent": None, "filter": "True", "side": "with_gap", "decision": "open",
             "hold": "eod", "status": "proposed", "rationale": "", "results": {}}
    tree = {"nodes": [node, after], "scans": 0}
    T.evaluate(tree, df, "discovery")  # the node after a regraded one is still measured
    assert node["status"] == "pruned" and after["status"] != "proposed"
    assert node["results"]["rules"] == config.RULES
    assert "validation" not in node["results"] and node["results"]["superseded"]["validation"]["node"]["n"] == 20
    # Same rules: a node past discovery is left alone.
    node["status"] = "validated"
    T.evaluate(tree, df, "discovery")
    assert node["status"] == "validated"
