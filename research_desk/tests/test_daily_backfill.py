"""A symbol new to the universe needs its full daily history, not the incremental tail.
Run 49450156100 (2026-12-15) widened the universe to 4025 names, but update_daily fetched
only the last 10 days for every symbol, so the 3524 new names produced almost no events."""
from __future__ import annotations

from datetime import date, datetime

import pandas as pd

from research_desk import build, config


class C:
    def __init__(self):
        self.calls = []

    def bars(self, symbols, timeframe, start, end):
        self.calls.append((tuple(symbols), pd.Timestamp(start).date()))
        d = pd.bdate_range(start, end)
        return pd.DataFrame([{"symbol": s, "t": pd.Timestamp(x, tz="America/New_York"), "o": 1, "h": 1,
                              "l": 1, "c": 1, "v": 1, "vw": 1, "n": 1} for s in symbols for x in d])


def test_new_symbols_get_full_history(tmp_path):
    old = pd.DataFrame({"symbol": "AAA", "date": pd.bdate_range("2023-01-03", "2024-06-03"),
                        "o": 1, "h": 1, "l": 1, "c": 1, "v": 1, "vw": 1, "n": 1})
    old.to_csv(tmp_path / build.DAILY_FILE, index=False, compression="gzip")
    c = C()
    df = build.update_daily(c, ["AAA", "BBB"], tmp_path, date(2024, 6, 10))
    starts = {s: st for syms, st in c.calls for s in syms}
    assert starts["BBB"] == config.WARMUP_START
    assert starts["AAA"] > date(2024, 5, 1)  # known symbol: incremental tail only
    assert df[df["symbol"] == "BBB"]["date"].min().date() == config.WARMUP_START


def test_symbols_with_only_a_tail_are_backfilled_once(tmp_path):
    # Run 49450156100 saved 3524 new names with ~10 days each; run 49509837015 then saw them
    # as known and kept the tail. A symbol counts as complete only once fetched from WARMUP_START.
    old = pd.DataFrame({"symbol": "BBB", "date": pd.bdate_range("2024-05-27", "2024-06-03"),
                        "o": 1, "h": 1, "l": 1, "c": 1, "v": 1, "vw": 1, "n": 1})
    old.to_csv(tmp_path / build.DAILY_FILE, index=False, compression="gzip")
    c = C()
    build.update_daily(c, ["BBB"], tmp_path, date(2024, 6, 10))
    assert c.calls[0][1] == config.WARMUP_START
    c2 = C()
    build.update_daily(c2, ["BBB"], tmp_path, date(2024, 6, 11))
    assert c2.calls[0][1] > date(2024, 5, 1)  # now complete: incremental
