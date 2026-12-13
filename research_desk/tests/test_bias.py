"""Stage 1 (bias): daily-bar outcomes for every gap, before any minute-level entry.
Noah 2026-12-13: "start broader first before looking at 1min data, find a consistent bias,
then start to look for entries ... this can be for option accounts for swinging trades"."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from research_desk import bias, cli, config, tree as T


def _daily(n=80, gap_at=60):
    d = pd.bdate_range("2024-01-02", periods=n)
    c = np.linspace(100, 120, n)
    o = np.r_[c[0], c[:-1]]  # open = prior close (no gap) ...
    o[gap_at] = c[gap_at - 1] * 1.05  # ... except one +5% gap
    return pd.DataFrame({"symbol": "AAA", "date": d, "o": o, "h": np.maximum(o, c) + 1,
                         "l": np.minimum(o, c) - 1, "c": c, "v": 1_000_000.0}), d[gap_at]


def _event(daily, day):
    i = daily.index[daily["date"] == day][0]
    return pd.DataFrame({"symbol": ["AAA"], "date": [day], "prev_date": [daily["date"][i - 1]],
                         "prev_c": [daily["c"][i - 1]], "open": [daily["o"][i]], "gap_pct": [0.05],
                         "gap_dir": [1], "news_cat": ["none"], "news_n": [0]})


def test_outcomes_from_daily_closes():
    daily, day = _daily()
    tab = bias.build_daily_table(_event(daily, day), daily, None, None)
    r, i = tab.iloc[0], daily.index[daily["date"] == day][0]
    c, o = daily["c"].to_numpy(), daily["o"].to_numpy()
    assert r["out_dopen_eod"] == pytest.approx(c[i] / o[i] - 1)
    assert r["out_dopen_d5"] == pytest.approx(c[i + 5] / o[i] - 1)
    assert r["out_dclose_d1"] == pytest.approx(c[i + 1] / c[i] - 1)
    assert np.isnan(r["out_dclose_d20"])  # only 19 sessions after the gap: exit unknown
    assert r["d0_gap_held"] == 1.0 and 0 <= r["d0_close_pos"] <= 1
    assert r["pre_gap_atr"] > 0


def test_spy_adjustment_uses_beta_and_same_window():
    daily, day = _daily()
    spy = daily.set_index("date")["c"] * 0 + 400.0
    spy[spy.index > day] = 404.0  # SPY +1% after the gap day
    spy_o = spy.copy()
    tab = bias.build_daily_table(_event(daily, day), daily, spy, spy_o)
    r = tab.iloc[0]
    beta = 1.0 if np.isnan(r.get("pre_beta", np.nan)) else min(max(r["pre_beta"], 0), 3)
    assert r["xout_dclose_d1"] == pytest.approx(r["out_dclose_d1"] - beta * 0.01)
    assert r["xout_dopen_eod"] == pytest.approx(r["out_dopen_eod"])  # SPY flat open->close


def test_close_features_only_for_close_entries():
    cols = ["pre_atr_pct", "d0_close_pos", "gap_dir"]
    T.validate_spec({"id": "b", "filter": "d0_close_pos > 0.5", "side": "long",
                     "decision": "dclose", "hold": "d10"}, cols)
    with pytest.raises(T.TreeError):
        T.validate_spec({"id": "b", "filter": "d0_close_pos > 0.5", "side": "long",
                         "decision": "dopen", "hold": "d10"}, cols)


def test_long_holds_cluster_by_month():
    # 20-day holds that start on neighbouring days share most of their path: one cluster per month.
    dates = pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04", "2024-02-01", "2024-02-02"])
    df = pd.DataFrame({"date": dates, "gap_dir": 1, "out_dclose_d20": [0.01, 0.02, 0.03, 0.01, 0.02]})
    assert T.rstats(df, "long", "dclose", "d20")["days"] == 2
    assert T.rstats(df.rename(columns={"out_dclose_d20": "out_dclose_d1"}), "long", "dclose", "d1")["days"] == 5


def test_bias_stage_cli_uses_its_own_tree_and_table(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BIAS_TREE_FILE", tmp_path / "bias_nodes.json")
    monkeypatch.setattr(config, "TREE_FILE", tmp_path / "nodes.json")
    rng = np.random.default_rng(0)
    d = pd.bdate_range("2024-01-02", "2025-06-30")
    tab = pd.DataFrame({"symbol": "AAA", "date": rng.choice(d, 600), "gap_dir": rng.choice([-1, 1], 600),
                        "gap_pct": 0.04, "news_cat": "none", "news_n": 0, "pre_atr_pct": rng.random(600)})
    for k in bias.HOLDS["dopen"]:
        tab[f"out_dopen_{k}"] = rng.normal(0, 0.02, 600)
    for k in bias.HOLDS["dclose"]:
        tab[f"out_dclose_{k}"] = rng.normal(0, 0.02, 600)
    monkeypatch.setattr(cli, "_table", lambda full, stage="entry": tab.copy() if stage == "bias" else pd.DataFrame())
    assert cli.main(["seed", "--stage", "bias"]) == 0
    assert cli.main(["evaluate", "--window", "discovery", "--stage", "bias"]) == 0
    nodes = json.loads((tmp_path / "bias_nodes.json").read_text())["nodes"]
    assert {n["decision"] for n in nodes} == {"dopen", "dclose"}
    assert all("discovery" in n["results"] for n in nodes)
    assert not (tmp_path / "nodes.json").exists()  # the entry tree is untouched
