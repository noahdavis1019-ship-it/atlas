"""Split-adjusted bars hide penny stocks and go stale after a later split.

RSLS (catalyst lane, 2026-12-15): before its 1-for-25 reverse split (May 2025) it traded
under $1, but split-adjusted bars show those closes x25, so its +95% / -58% gaps passed the
$5 PRICE_MIN floor. And a daily history cached before a split keeps the old scale, so the
ex-date looks like a gap. No network."""
from __future__ import annotations

from datetime import date, datetime

import pandas as pd

from research_desk import alpaca, build, config
from research_desk.tests.test_spin_offs import FakeSession


def test_splits_parsed_with_ratio(monkeypatch):
    monkeypatch.setattr(alpaca, "_headers", lambda: {})
    s = FakeSession([{"corporate_actions": {
        "reverse_splits": [{"symbol": "RSLS", "new_rate": 1, "old_rate": 25, "ex_date": "2025-05-09"}],
        "forward_splits": [{"symbol": "NVDA", "new_rate": 10, "old_rate": 1, "ex_date": "2024-06-10"}],
        "cash_dividends": [{"symbol": "NVDA", "ex_date": "2024-06-11"}]}, "next_page_token": None}])
    df = alpaca.Client(session=s).splits(["RSLS", "NVDA"], datetime(2023, 1, 1), datetime(2026, 12, 1))
    r = dict(zip(df["symbol"], df["ratio"]))
    assert r == {"RSLS": 1 / 25, "NVDA": 10.0}
    assert s.calls[0][1]["types"] == "forward_split,reverse_split"


def _daily(sym, closes, start="2025-03-03"):
    d = pd.bdate_range(start, periods=len(closes))
    return pd.DataFrame({"symbol": sym, "date": d, "o": closes, "h": closes, "l": closes,
                         "c": closes, "v": [1e8 / c for c in closes]})


def test_price_floor_uses_unadjusted_close():
    # adjusted prior close $12.50 = raw $0.50 x 25 (reverse split AFTER the event): dropped
    daily = _daily("RSLS", [12.5] * 30)
    ev = pd.DataFrame({"symbol": ["RSLS"], "date": [daily["date"].iloc[25]], "prev_c": [12.5]})
    sp = pd.DataFrame({"symbol": ["RSLS"], "date": pd.to_datetime(["2025-05-09"]), "ratio": [1 / 25]})
    kept, n = build.liquid_events(ev, daily, sp)
    assert kept.empty and n == 1
    # the same event AFTER the split is at its raw price: kept
    sp_before = sp.assign(date=pd.to_datetime(["2025-03-01"]))
    kept, n = build.liquid_events(ev, daily, sp_before)
    assert len(kept) == 1 and n == 0


def test_forward_split_does_not_drop_a_real_price():
    # NVDA-like: adjusted $4 = raw $40 / 10 before a 10-for-1 split: kept
    daily = _daily("NVDA", [4.0] * 30)
    ev = pd.DataFrame({"symbol": ["NVDA"], "date": [daily["date"].iloc[25]], "prev_c": [4.0]})
    sp = pd.DataFrame({"symbol": ["NVDA"], "date": pd.to_datetime(["2025-06-10"]), "ratio": [10.0]})
    assert len(build.liquid_events(ev, daily, sp)[0]) == 1


class C:
    def __init__(self):
        self.calls = []

    def bars(self, symbols, timeframe, start, end):
        self.calls.append((tuple(symbols), pd.Timestamp(start).date()))
        d = pd.bdate_range(start, end)
        return pd.DataFrame([{"symbol": s, "t": pd.Timestamp(x, tz="America/New_York"), "o": 2, "h": 2,
                              "l": 2, "c": 2, "v": 1, "vw": 2, "n": 1} for s in symbols for x in d])


def test_cached_history_refetched_after_a_split(tmp_path):
    old = pd.concat([_daily(s, [1.0] * 30, "2023-01-03") for s in ("AAA", "BBB")])
    old.to_csv(tmp_path / build.DAILY_FILE, index=False, compression="gzip")
    sp = pd.DataFrame({"symbol": ["AAA"], "date": pd.to_datetime(["2023-02-14"]), "ratio": [2.0]})
    c = C()
    df = build.update_daily(c, ["AAA", "BBB"], tmp_path, date(2023, 2, 20), sp)
    starts = {s: st for syms, st in c.calls for s in syms}
    assert starts["AAA"] == config.WARMUP_START  # split since caching: whole history again
    assert starts["BBB"] > config.WARMUP_START
    a = df[df["symbol"] == "AAA"]
    assert (a["c"] == 2).all()  # no stale pre-split rows left behind
    # next run: the split is already applied, AAA goes back to the tail
    c2 = C()
    build.update_daily(c2, ["AAA", "BBB"], tmp_path, date(2023, 2, 21), sp)
    assert {s: st for syms, st in c2.calls for s in syms}["AAA"] > config.WARMUP_START
