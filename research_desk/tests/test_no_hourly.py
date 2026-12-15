"""Run 49474869477 (2026-12-15): hourly bars are S&P-only by design, so a liquid non-S&P
name has no hourly file; its empty frame crashed hourly_trend_at and the whole build."""
from __future__ import annotations

import numpy as np
import pandas as pd

from research_desk import build, features as F


def test_missing_hourly_file_gives_nan_features(tmp_path):
    h = build.load_hourly(tmp_path, "NOPE")
    out = F.hourly_trend_at(h, pd.Timestamp("2024-03-01 09:30", tz="America/New_York"))
    assert set(out) == {"pre_h1_ema_spread", "pre_h4_ema_spread", "pre_h1_ret10"}
    assert all(np.isnan(v) for v in out.values())


def test_one_failing_event_is_counted_not_fatal(tmp_path, monkeypatch):
    ev = pd.DataFrame({"symbol": ["A", "B"], "date": pd.to_datetime(["2024-03-01", "2024-03-01"]),
                       "prev_c": [10.0, 10.0], "open": [11.0, 11.0], "gap_pct": [0.1, 0.1], "gap_dir": [1, 1]})
    daily = pd.DataFrame({"symbol": ["A", "B"], "date": pd.to_datetime(["2024-02-29"] * 2),
                          "o": 10.0, "h": 10.0, "l": 10.0, "c": 10.0, "v": 1.0})
    monkeypatch.setattr(build, "load_minutes", lambda home, s, d: (_ for _ in ()).throw(ValueError("bad")) if s == "A" else None)
    feats, counts = build.build_features(ev, daily, tmp_path)
    assert counts["skipped"]["feature_error"] == 1 and counts["skipped"]["no_minute_file"] == 1
