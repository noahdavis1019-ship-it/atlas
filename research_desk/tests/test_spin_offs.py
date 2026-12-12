"""Spin-off ex-dates: the parent drops by the child's value; with split-only bars that
looks like a gap but is not a catalyst move. Those events are dropped. No network."""
from __future__ import annotations

from datetime import datetime

import pandas as pd
import pytest

from research_desk import alpaca, build


class FakeResp:
    def __init__(self, js):
        self.status_code, self._js, self.headers = 200, js, {}

    def json(self):
        return self._js


class FakeSession:
    def __init__(self, pages):
        self.pages, self.calls = list(pages), []

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append((url, dict(params)))
        return FakeResp(self.pages.pop(0))


@pytest.fixture(autouse=True)
def _no_creds(monkeypatch):
    monkeypatch.setattr(alpaca, "_headers", lambda: {})


def test_spin_offs_parsed_across_pages():
    s = FakeSession([
        {"corporate_actions": {"spin_offs": [{"source_symbol": "GE", "new_symbol": "GEV", "ex_date": "2024-04-02"}]},
         "next_page_token": "p2"},
        {"corporate_actions": {"spin_offs": [{"source_symbol": "FLEX", "new_symbol": "NXT", "ex_date": "2024-01-03"}],
                               "cash_dividends": [{"symbol": "GE", "ex_date": "2024-03-07"}]},
         "next_page_token": None},
    ])
    df = alpaca.Client(session=s).spin_offs(["GE", "FLEX"], datetime(2024, 1, 1), datetime(2024, 12, 31))
    assert sorted(df["symbol"]) == ["FLEX", "GE"]
    assert set(df["date"].astype(str)) == {"2024-01-03", "2024-04-02"}
    assert "/v1/corporate-actions" in s.calls[0][0]
    assert s.calls[0][1]["types"] == "spin_off"
    assert s.calls[1][1]["page_token"] == "p2"


def test_drop_spin_off_events_keeps_other_days():
    ev = pd.DataFrame({"symbol": ["GE", "GE", "TER"],
                       "date": pd.to_datetime(["2024-04-02", "2024-04-23", "2025-01-30"]),
                       "gap_pct": [-0.199, 0.05, -0.164]})
    so = pd.DataFrame({"symbol": ["GE"], "date": pd.to_datetime(["2024-04-02"])})
    kept, n = build.drop_spin_offs(ev, so)
    assert n == 1
    assert list(zip(kept["symbol"], kept["date"].astype(str))) == [("GE", "2024-04-23"), ("TER", "2025-01-30")]


def test_drop_spin_off_events_with_no_actions():
    ev = pd.DataFrame({"symbol": ["GE"], "date": pd.to_datetime(["2024-04-02"]), "gap_pct": [-0.2]})
    kept, n = build.drop_spin_offs(ev, pd.DataFrame(columns=["symbol", "date"]))
    assert n == 0 and len(kept) == 1


def test_spin_off_child_ticker_has_no_events_before_it_listed():
    # SNDK (from WDC, ex-date 2025-02-24): rows on 02-18/02-20 were when-issued or another
    # security under the ticker, not Sandisk's regular-way trading.
    ev = pd.DataFrame({"symbol": ["SNDK", "SNDK", "SNDK", "WDC"],
                       "date": pd.to_datetime(["2025-02-18", "2025-02-20", "2025-03-03", "2025-02-24"]),
                       "gap_pct": [0.106, 0.065, 0.035, -0.234]})
    so = pd.DataFrame({"symbol": ["WDC"], "new_symbol": ["SNDK"], "date": pd.to_datetime(["2025-02-24"])})
    kept, n = build.drop_spin_offs(ev, so)
    assert n == 3
    assert list(zip(kept["symbol"], kept["date"].astype(str))) == [("SNDK", "2025-03-03")]


def test_spin_offs_return_new_symbol():
    s = FakeSession([{"corporate_actions": {"spin_offs": [
        {"source_symbol": "WDC", "new_symbol": "SNDK", "ex_date": "2025-02-24"}]}, "next_page_token": None}])
    df = alpaca.Client(session=s).spin_offs(["WDC"], datetime(2025, 1, 1), datetime(2025, 12, 31))
    assert list(df["new_symbol"]) == ["SNDK"]
