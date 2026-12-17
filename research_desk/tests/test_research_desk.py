"""Research desk tests. Synthetic data only; no network, no credentials."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from research_desk import config, events, features as F, news, tree as T

NY = "America/New_York"


# ------------------------------------------------------------------ news
def test_classify_priority():
    assert news.classify("Acme Q3 earnings beat; raises full-year guidance") == "earnings"
    assert news.classify("Acme raises full-year outlook") == "guidance"
    assert news.classify("Goldman upgrades Acme to Buy, price target $50") == "analyst"
    assert news.classify("Acme CEO speaks at conference") == "other"
    assert news.summarize([]) == ("none", 0)
    assert news.summarize(["CEO speaks", "Acme Q2 results top estimates"]) == ("earnings", 2)


# ------------------------------------------------------------------ events
SESSIONS = pd.DatetimeIndex(pd.to_datetime(["2024-03-01", "2024-03-04", "2024-03-05"]))  # Fri, Mon, Tue


def _news(ts, sym="AAA", h="Acme Q4 earnings beat"):
    return pd.DataFrame({"symbol": [sym] * len(ts), "t": pd.to_datetime(ts).tz_localize(NY), "headline": [h] * len(ts)})


def test_news_session_assignment():
    n = _news(["2024-03-01 18:00", "2024-03-02 12:00", "2024-03-05 08:00", "2024-03-05 11:00"])
    out = events.session_of_news(n, SESSIONS)
    got = list(zip(out["session"].dt.strftime("%m-%d"), out["when"]))
    assert got == [("03-04", "preopen"), ("03-04", "preopen"), ("03-05", "preopen"), ("03-05", "intraday")]


def _daily(opens, closes, vols=None):
    n = len(opens)
    return pd.DataFrame({"symbol": "AAA", "date": pd.to_datetime(["2024-03-01", "2024-03-04", "2024-03-05"][:n]),
                         "o": opens, "h": np.maximum(opens, closes) + 1, "l": np.minimum(opens, closes) - 1,
                         "c": closes, "v": vols or [1e6] * n})


def test_detect_gap_and_news_events(monkeypatch):
    monkeypatch.setattr(config, "NEWS_ONLY_EVENTS", True)  # off by default since 2026-12-10
    d = _daily([100, 103, 100.5], [100, 100, 100])  # Mon gap +3%, Tue gap +0.5%
    no_news = events.detect(d, pd.DataFrame(columns=["symbol", "t", "headline"]))
    assert list(no_news["date"].dt.strftime("%m-%d")) == ["03-04"]
    with_news = events.detect(d, _news(["2024-03-04 17:00"]))  # earnings after Mon close -> Tue
    assert list(with_news["date"].dt.strftime("%m-%d")) == ["03-04", "03-05"]
    assert with_news.iloc[1]["news_cat"] == "earnings"
    other = events.detect(d, _news(["2024-03-04 17:00"], h="CEO interview"))
    assert list(other["date"].dt.strftime("%m-%d")) == ["03-04"]  # "other" news alone is not an event


def test_detect_ignores_same_day_volume():
    a = events.detect(_daily([100, 103, 100.5], [100, 100, 100], [1e6, 1e6, 1e6]), pd.DataFrame(columns=["symbol", "t", "headline"]))
    b = events.detect(_daily([100, 103, 100.5], [100, 100, 100], [1e6, 1e6, 9e9]), pd.DataFrame(columns=["symbol", "t", "headline"]))
    assert a["date"].tolist() == b["date"].tolist()


# ------------------------------------------------------------------ features
def test_daily_context_uses_prior_sessions_only():
    dates = pd.bdate_range("2023-01-02", periods=300)
    c = pd.Series(np.linspace(50, 150, 300))
    d = pd.DataFrame({"symbol": "AAA", "date": dates, "o": c, "h": c + 1, "l": c - 1, "c": c, "v": 1e6})
    a = F.daily_context(d)
    d2 = d.copy()
    d2.loc[299, ["c", "h", "l", "v"]] = [10.0, 300.0, 5.0, 9e9]  # change the last day only
    b = F.daily_context(d2)
    pre = [x for x in a.columns if x.startswith("pre_")]
    pd.testing.assert_frame_equal(a.loc[[299], pre], b.loc[[299], pre])


def test_volume_profile_poc():
    m = pd.DataFrame({"o": [10, 11, 12], "h": [10.1, 11.1, 12.1], "l": [9.9, 10.9, 11.9],
                      "c": [10, 11, 12], "v": [100, 5000, 100], "vw": [10, 11, 12]})
    vp = F.volume_profile(m)
    assert abs(vp["poc"] - 11) < 0.1 and vp["val"] <= 11 <= vp["vah"]


def _minutes(day, start_px, drift):
    t = pd.date_range(f"{day} 04:00", f"{day} 19:59", freq="1min", tz=NY)
    px = start_px + drift * np.arange(len(t))
    return pd.DataFrame({"t": t, "o": px, "h": px + 0.05, "l": px - 0.05, "c": px + 0.01, "v": 1000.0, "vw": px})


def test_minute_features_entries_and_outcomes():
    m = pd.concat([_minutes("2024-03-04", 100, 0.0), _minutes("2024-03-05", 103, 0.001)], ignore_index=True)
    ev = pd.Series({"date": pd.Timestamp("2024-03-05"), "prev_date": pd.Timestamp("2024-03-04"),
                    "prev_c": 100.01, "gap_dir": 1})
    f = F.minute_features(m, ev)
    reg = m[(m["t"].dt.date == pd.Timestamp("2024-03-05").date()) & (m["t"].dt.hour * 60 + m["t"].dt.minute >= 570)
            & (m["t"].dt.hour < 16)]
    open_px, close_px = reg["o"].iloc[0], reg["c"].iloc[-1]
    assert f["_entry_open"] == pytest.approx(open_px)
    assert f["out_open_eod"] == pytest.approx(close_px / open_px - 1)
    bar_0944 = reg[(reg["t"].dt.hour == 9) & (reg["t"].dt.minute == 44)]["c"].iloc[0]
    assert f["_entry_or15"] == pytest.approx(bar_0944)
    assert f["pre_open_above_vah"] == 1.0  # opened above a flat prior day
    assert f["or15_gap_filled"] == 0.0


# ------------------------------------------------------------------ tree
def _table(n=80, mean=0.01, seed=0):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2024-01-02", periods=n)
    r = mean + rng.normal(0, 0.005, n)
    return pd.DataFrame({"symbol": "AAA", "date": dates, "gap_pct": 0.03, "gap_dir": 1, "news_cat": "earnings",
                         "news_n": 1, "pre_above_ema50": 1.0, "or15_ret": 0.001, "out_open_eod": r,
                         "out_close_d2": r})


def test_lookahead_filter_refused():
    tree = {"nodes": []}
    T.add_node(tree, id="X", filter="or15_ret > 0", side="long", decision="open", hold="eod", rationale="r")
    counts = T.evaluate(tree, _table(), "discovery")
    assert tree["nodes"][0]["status"] == "invalid"
    assert counts["skipped"] == {"invalid_spec": 1}


def test_horizon_must_match_entry():
    with pytest.raises(T.TreeError):
        T.add_node({"nodes": []}, id="X", filter="True", side="long", decision="close", hold="eod", rationale="r")


def test_discovery_promising_and_pruned():
    tree = {"nodes": []}
    T.add_node(tree, id="R", filter="True", side="long", decision="open", hold="eod", rationale="r")
    T.add_node(tree, id="S", filter="True", side="short", decision="open", hold="eod", rationale="r")
    T.evaluate(tree, _table(), "discovery")
    assert [n["status"] for n in tree["nodes"]] == ["promising", "pruned"]


def test_too_few():
    tree = {"nodes": []}
    T.add_node(tree, id="R", filter="True", side="long", decision="open", hold="eod", rationale="r")
    T.evaluate(tree, _table(n=config.MIN_N - 1), "discovery")
    assert tree["nodes"][0]["status"] == "too_few"


def test_spec_frozen_after_evaluation():
    tree = {"nodes": []}
    T.add_node(tree, id="R", filter="True", side="long", decision="open", hold="eod", rationale="r")
    T.evaluate(tree, _table(), "discovery")
    tree["nodes"][0]["filter"] = "gap_pct > 0.05"
    with pytest.raises(T.TreeError, match="spec changed"):
        T.evaluate(tree, _table(), "discovery")


def test_holdout_runs_once_and_empty_window_changes_nothing():
    tree = {"nodes": []}
    T.add_node(tree, id="R", filter="True", side="long", decision="open", hold="eod", rationale="r")
    T.evaluate(tree, _table(), "discovery")
    empty = T.evaluate(tree, _table(), "validation")  # table has no validation-window rows
    assert empty["skipped"] == {"window_empty": 1} and tree["nodes"][0]["status"] == "promising"
    val = _table().assign(date=pd.bdate_range("2025-07-01", periods=80))
    T.approve(tree, "R")  # the review gate (test_review_gate.py)
    T.evaluate(tree, val, "validation")
    assert tree["nodes"][0]["status"] == "validated"
    hold = _table(mean=-0.01).assign(date=pd.bdate_range("2026-01-02", periods=80))
    T.evaluate(tree, hold, "holdout")
    assert tree["nodes"][0]["status"] == "holdout_fail"
    again = T.evaluate(tree, _table().assign(date=pd.bdate_range("2026-01-02", periods=80)), "holdout")
    assert again["attempted"] == 0 and tree["nodes"][0]["status"] == "holdout_fail"


def test_with_gap_sign_and_cost():
    df = pd.DataFrame({"gap_dir": [1, -1], "out_open_eod": [0.01, -0.01]})
    r = T.net_returns(df, "with_gap", "open", "eod")
    assert list(r.round(6)) == [round(0.01 - config.COST_BPS / 1e4, 6)] * 2
