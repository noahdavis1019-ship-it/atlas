"""Pullback entries, volume-delta features, gap-only events, web catalyst tags."""
import numpy as np
import pandas as pd
import pytest

from research_desk import config, events, features as F, tree as T

NY = "America/New_York"


def _day(day, path):
    """Regular-session 1m bars 09:30-15:59 following `path` (one price per bar), plus flat premarket."""
    reg_t = pd.date_range(f"{day} 09:30", f"{day} 15:59", freq="1min", tz=NY)
    px = np.asarray(path, float)
    assert len(px) == len(reg_t)
    o = np.r_[px[0], px[:-1]]
    reg = pd.DataFrame({"t": reg_t, "o": o, "h": np.maximum(o, px) + 0.02, "l": np.minimum(o, px) - 0.02,
                        "c": px, "v": 1000.0, "vw": (o + px) / 2})
    pm_t = pd.date_range(f"{day} 08:00", f"{day} 09:29", freq="1min", tz=NY)
    pm = pd.DataFrame({"t": pm_t, "o": px[0], "h": px[0] + 0.02, "l": px[0] - 0.02, "c": px[0], "v": 10.0, "vw": px[0]})
    return pd.concat([pm, reg], ignore_index=True)


def _event(gap_dir=1, prev_c=100.0, atr=0.02):
    return pd.Series({"date": pd.Timestamp("2024-03-05"), "prev_date": pd.Timestamp("2024-03-04"),
                      "prev_c": prev_c, "gap_dir": gap_dir, "pre_atr_pct": atr})


def _gap_up_pullback():
    """Prev day flat at 100 (high 100.02). Gap to 104, run to 106 by 09:45,
    pull back to 103 at 11:00, close 107."""
    n = 390
    path = np.empty(n)
    path[:15] = np.linspace(104, 106, 15)      # 09:30-09:44
    path[15:90] = np.linspace(106, 103, 75)    # 09:45-10:59 pullback
    path[90:] = np.linspace(103, 107, n - 90)  # rally to close
    prev = _day("2024-03-04", np.full(n, 100.0))
    return pd.concat([prev, _day("2024-03-05", path)], ignore_index=True), path


def test_gap50_pullback_entry_and_outcomes():
    m, path = _gap_up_pullback()
    f = F.minute_features(m, _event())
    level = (100.0 + 104.0) / 2  # 102: never reached (low is ~103) -> no trade
    assert np.isnan(f["_entry_pb_gap50"])
    assert np.isnan(f["out_pb_gap50_eod"])
    # or15 low is ~104 - 0.02: reached during the pullback -> filled at the level
    or15_low = float(m[(m["t"].dt.date == pd.Timestamp("2024-03-05").date())
                       & (m["t"].dt.hour * 60 + m["t"].dt.minute).between(570, 584)]["l"].min())
    assert f["_entry_pb_or15"] == pytest.approx(or15_low)
    assert f["out_pb_or15_eod"] == pytest.approx(path[-1] / or15_low - 1)
    # stop is 0.25 ATR = 0.5 below 104; the low after fill is ~103 -> stopped
    stop = or15_low - config.STOP_ATR * 0.02 * 100.0
    assert f["out_pb_or15_eods"] == pytest.approx(stop / or15_low - 1)
    assert f["or15_pb_or15_dist"] > 0
    assert level < 103  # documents why gap50 did not fill


def test_gap_down_mirror_is_short_side():
    m, path = _gap_up_pullback()
    mm = m.copy()
    for c in ("o", "h", "l", "c", "vw"):
        mm[c] = 200.0 - m[c]
    mm["h"], mm["l"] = 200.0 - m["l"], 200.0 - m["h"]
    f = F.minute_features(mm, _event(gap_dir=-1, prev_c=100.0))
    or15_high = float(mm[(mm["t"].dt.date == pd.Timestamp("2024-03-05").date())
                         & (mm["t"].dt.hour * 60 + mm["t"].dt.minute).between(570, 584)]["h"].max())
    assert f["_entry_pb_or15"] == pytest.approx(or15_high)
    # raw outcome: price fell from the entry -> negative raw return; with_gap flips it positive
    assert f["out_pb_or15_eod"] < 0


def test_dynamic_level_uses_previous_bar_only():
    m, _ = _gap_up_pullback()
    a = F.minute_features(m, _event())
    b_m = m.copy()
    # Change a bar AFTER the fill: entry must not move
    day = b_m["t"].dt.date == pd.Timestamp("2024-03-05").date()
    late = day & (b_m["t"].dt.hour == 15)
    b_m.loc[late, "v"] = 1e9
    b = F.minute_features(b_m, _event())
    for lvl in F.LEVELS:
        x, y = a[f"_entry_pb_{lvl}"], b[f"_entry_pb_{lvl}"]
        assert (np.isnan(x) and np.isnan(y)) or x == pytest.approx(y), lvl


def test_level_on_wrong_side_at_0945_is_no_trade():
    # gap up but price at 09:45 is already below the prior high -> prev_ext is not a pullback level
    n = 390
    path = np.r_[np.linspace(103, 99.5, 15), np.full(n - 15, 99.5)]
    prev = _day("2024-03-04", np.full(n, 100.0))
    m = pd.concat([prev, _day("2024-03-05", path)], ignore_index=True)
    f = F.minute_features(m, _event())
    assert np.isnan(f["_entry_pb_prev_ext"])


def test_delta_ratio_features():
    m, _ = _gap_up_pullback()
    f = F.minute_features(m, _event())
    assert f["or15_delta_ratio"] > 0.9          # first 15 minutes all up-bars
    assert f["or15_delta_with_gap"] == pytest.approx(f["or15_delta_ratio"])
    assert -1 <= f["day_delta_ratio"] <= 1
    assert f["pre_prev_delta_ratio"] == pytest.approx(0.0)  # flat prior day


def test_pullback_decisions_known_columns():
    cols = ["gap_pct", "pre_atr_pct", "or15_ret", "day_ret_oc", "out_pb_vwap_eods"]
    node = {"id": "x", "filter": "or15_ret > 0 and pre_atr_pct > 0", "side": "with_gap",
            "decision": "pb_vwap", "hold": "eods"}
    T.validate_spec(node, cols)
    with pytest.raises(T.TreeError):
        T.validate_spec({**node, "filter": "day_ret_oc > 0"}, cols)


def test_events_are_gap_only_at_three_percent(monkeypatch):
    d = pd.DataFrame({"symbol": "AAA", "date": pd.to_datetime(["2024-03-01", "2024-03-04", "2024-03-05", "2024-03-06"]),
                      "o": [100, 102.5, 103, 100.5], "h": 110, "l": 90, "c": [100, 100, 100, 100], "v": 1e6})
    news = pd.DataFrame({"symbol": ["AAA"], "t": pd.to_datetime(["2024-03-05 17:00"]).tz_localize(NY),
                         "headline": ["Acme Q4 earnings beat"]})
    ev = events.detect(d, news)
    assert list(ev["date"].dt.strftime("%m-%d")) == ["03-05"]  # 2.5% gap and news-only day excluded
    monkeypatch.setattr(config, "NEWS_ONLY_EVENTS", True)
    ev2 = events.detect(d, news)
    assert list(ev2["date"].dt.strftime("%m-%d")) == ["03-05", "03-06"]


def test_web_tags_merge(tmp_path, monkeypatch):
    from research_desk import build
    p = tmp_path / "web_tags.csv"
    p.write_text("symbol,date,web_cat,source\nAAA,2024-03-05,earnings,https://example.com/x\n")
    monkeypatch.setattr(config, "WEB_TAGS_FILE", p)
    df = pd.DataFrame({"symbol": ["AAA", "BBB"], "date": pd.to_datetime(["2024-03-05", "2024-03-05"])})
    out = build.apply_web_tags(df)
    assert out["web_cat"].tolist() == ["earnings", "unchecked"]


def test_untagged_lists_largest_gaps_first(tmp_path, monkeypatch, capsys):
    from research_desk import cli
    feats = tmp_path / "f.csv.gz"
    pd.DataFrame({"symbol": ["AAA", "BBB", "CCC"], "date": ["2024-03-05", "2024-03-06", "2024-03-07"],
                  "prev_date": ["2024-03-04", "2024-03-05", "2024-03-06"],
                  "gap_pct": [0.03, -0.09, 0.05]}).to_csv(feats, index=False, compression="gzip")
    tags = tmp_path / "t.csv"
    tags.write_text("symbol,date,web_cat,source\nCCC,2024-03-07,earnings,https://example.com\n")
    monkeypatch.setattr(config, "DISCOVERY_FEATURES", feats)
    monkeypatch.setattr(config, "WEB_TAGS_FILE", tags)
    assert cli.main(["untagged", "--n", "5"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("2 untagged of 3")
    assert out[1:] == ["BBB,2024-03-06,-9.0%", "AAA,2024-03-05,+3.0%"]


def test_split_finds_the_profitable_tercile_and_counts_scans():
    rng = np.random.default_rng(0)
    n = 300
    x = rng.uniform(0, 1, n)
    r = np.where(x > 0.67, 0.01, -0.005) + rng.normal(0, 0.002, n)
    df = pd.DataFrame({"symbol": "A", "date": pd.date_range("2024-01-01", periods=n), "gap_pct": 0.04,
                       "gap_dir": 1, "pre_x": x, "day_y": x, "out_open_eod": r})
    tree = {"nodes": []}
    T.add_node(tree, id="R", filter="True", side="with_gap", decision="open", hold="eod", rationale="r")
    rows = T.split(tree, df, "R")
    assert rows[0]["feature"] == "pre_x" and rows[0]["filter"].startswith("pre_x >=")
    assert rows[0]["mean_bps"] > 50
    assert all(not r_["feature"].startswith("day_") for r_ in rows)  # not known at the open
    assert tree["scans"] == len(rows)


def test_parent_is_judged_on_its_own_hold():
    n = 200
    rng = np.random.default_rng(1)
    df = pd.DataFrame({"symbol": "A", "date": pd.date_range("2024-01-01", periods=n), "gap_pct": 0.04, "gap_dir": 1,
                       "out_pb_vwap_eods": -0.004 + rng.normal(0, 0.001, n),
                       "out_pb_vwap_eod": 0.006 + rng.normal(0, 0.002, n)})
    tree = {"nodes": []}
    T.add_node(tree, id="P", filter="True", side="with_gap", decision="pb_vwap", hold="eods", rationale="r")
    T.add_node(tree, id="P.1", parent="P", filter="True", side="with_gap", decision="pb_vwap", hold="eod", rationale="r")
    T.evaluate(tree, df, "discovery")
    st = {x["id"]: x["status"] for x in tree["nodes"]}
    assert st == {"P": "pruned", "P.1": "promising"}


def test_child_filter_includes_parent_conditions():
    tree = {"nodes": []}
    T.add_node(tree, id="P", filter="gap_pct >= 0.05", side="with_gap", decision="open", hold="eod", rationale="r")
    c = T.add_node(tree, id="P.1", parent="P", filter="pre_above_ema50 == 1", side="with_gap",
                   decision="open", hold="eod", rationale="r")
    assert c["filter"] == "(gap_pct >= 0.05) and (pre_above_ema50 == 1)"
    # already restated by the caller (as split prints it): not doubled
    c2 = T.add_node(tree, id="P.2", parent="P", filter="(gap_pct >= 0.05) and pre_atr_pct < 0.03",
                    side="with_gap", decision="open", hold="eod", rationale="r")
    assert c2["filter"] == "(gap_pct >= 0.05) and pre_atr_pct < 0.03"


def test_holdout_and_validation_wait_when_too_few_trades():
    n = 40
    df = pd.DataFrame({"symbol": "A", "date": pd.to_datetime(["2025-08-01"] * n + ["2026-02-02"] * 3),
                       "gap_pct": 0.04, "gap_dir": 1,
                       "out_close_d5": [0.01] * n + [np.nan] * 3})  # 2026 rows: no 5-day outcome yet
    tree = {"nodes": []}
    T.add_node(tree, id="X", filter="True", side="long", decision="close", hold="d5", rationale="r")
    tree["nodes"][0]["status"] = "validated"
    c = T.evaluate(tree, df, "holdout")
    node = tree["nodes"][0]
    assert node["status"] == "validated" and "holdout" not in node["results"]
    assert c["skipped"].get("too_few_outcomes") == 1
    tree["nodes"][0]["status"] = "promising"
    small = df.iloc[:5]
    T.evaluate(tree, small, "validation")
    assert tree["nodes"][0]["status"] == "promising" and "validation" not in tree["nodes"][0]["results"]
