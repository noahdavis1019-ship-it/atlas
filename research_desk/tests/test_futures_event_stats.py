"""futures_event_stats: the non-equity futures event screen's pre-registered analysis."""
import numpy as np
import pandas as pd

from research_desk import futures_event_stats as S


def _rows(n_ev, n_ctl, seed=0, edge=0.0, sd=30.0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2024-01-02", "2025-06-30")
    out = []
    for i, d in enumerate(rng.choice(days, n_ev, replace=False)):
        out.append({"rule": "T1", "date": d, "gross": rng.normal(edge, sd), "cost": 1.7, "ctl": False,
                    "group": "10y/30y" if i % 2 else "other"})
    for d in rng.choice(days, n_ctl, replace=False):
        out.append({"rule": "T1", "date": d, "gross": rng.normal(0, sd), "cost": 1.7, "ctl": True})
    return out


def test_noise_fails_and_a_planted_edge_passes_with_its_context_split():
    noise = S.analyze(_rows(300, 200, seed=1), ["T1"])
    assert not any(l.endswith("PASS") for l in noise), noise
    lines = S.analyze(_rows(300, 200, seed=1, edge=15.0), ["T1"])
    assert any(l.startswith("S T1") and l.endswith("PASS") for l in lines), lines
    assert any(l.strip().startswith("T1 [10y/30y] context") for l in lines)


def test_rule_under_min_n_is_reported_underpowered_and_never_scored():
    lines = S.analyze(_rows(18, 200, seed=2, edge=50.0), ["T1", "F1"])
    assert "N T1: n=18 UNDERPOWERED (dropped, not dead)" in lines
    assert "N F1: n=0 UNDERPOWERED (dropped, not dead)" in lines
    assert not any(l.startswith(("S T1", "S F1")) for l in lines)


def test_an_edge_that_does_not_beat_its_control_fails():
    rows = _rows(300, 200, seed=3, edge=15.0)
    for r in rows:
        if r["ctl"]:
            r["gross"] += 30.0  # the non-event days pay more than the events
    lines = S.analyze(rows, ["T1"])
    assert not any(l.endswith("PASS") for l in lines), lines


def test_a_small_steady_edge_fails_on_t_alone():
    # +2.0 bps net every half and outside the crash, but +-30 bps swings: t ~ 1.1 < 2, so only t fails
    days = pd.bdate_range("2024-01-02", "2025-06-30")[:300]
    rows = [{"rule": "T1", "date": d, "gross": 3.7 + (30.0 if i % 2 else -30.0), "cost": 1.7, "ctl": False}
            for i, d in enumerate(days)]
    rows += [{"rule": "T1", "date": d, "gross": 0.0, "cost": 1.7, "ctl": True} for d in days[:50]]
    lines = S.analyze(rows, ["T1"])
    s = [l for l in lines if l.startswith("S T1")][0]
    assert "net=+2.0" in s and not s.endswith("PASS"), s
