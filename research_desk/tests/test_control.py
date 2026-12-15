"""Non-gap control for the gap-up fade (swing lane, 2026-12-15): is B-dopen-d5.F.1 a gap
effect or high-beta names lagging SPY? Same names, random quiet days, same columns. No network."""
from __future__ import annotations

import numpy as np
import pandas as pd

from research_desk import build


def _daily():
    d = pd.bdate_range("2024-01-02", periods=120)
    rows = []
    for s in ("AAA", "BBB"):
        c = 50.0
        for i, x in enumerate(d):
            o = c * (1.05 if i in (30, 70) else 1.001)  # two 5% gap-ups, quiet otherwise
            c = o * 1.0005
            rows.append({"symbol": s, "date": x, "o": o, "h": o * 1.01, "l": o * 0.99, "c": c, "v": 2e6})
    return pd.DataFrame(rows)


def test_control_days_are_quiet_matched_and_not_after_a_gap():
    daily = _daily()
    d = daily.sort_values(["symbol", "date"])
    d["prev_c"] = d.groupby("symbol")["c"].shift()
    d["gap_pct"] = d["o"] / d["prev_c"] - 1
    ev = d[d["gap_pct"] >= 0.03].rename(columns={"o": "open"}).assign(gap_dir=1)
    ev = ev[ev["symbol"] == "AAA"]  # only AAA gapped up in the event set
    ctl = build.control_events(ev, daily, seed=0)
    assert set(ctl["symbol"]) == {"AAA"}
    assert len(ctl) == len(ev)  # one quiet day per gap-up of the same name
    assert (ctl["gap_pct"].abs() < 0.01).all() and (ctl["gap_dir"] == 1).all()
    gaps = pd.to_datetime(ev["date"]).tolist()
    sess = pd.DatetimeIndex(sorted(daily["date"].unique()))
    for x in pd.to_datetime(ctl["date"]):
        for g in gaps:
            assert not (0 <= sess.get_loc(x) - sess.get_loc(g) <= 5)  # not inside a gap's own hold
    again = build.control_events(ev, daily, seed=0)
    assert ctl["date"].tolist() == again["date"].tolist()  # seeded
