"""Universe = liquid US stocks, not only today's S&P 500 (Noah 2026-12-13: "it doesn't just
have to be SPY it can be any liquid stocks"). Delisted names count (survivorship), and an
event needs liquidity known BEFORE its open."""
from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd

from research_desk import build, config


class C:
    def __init__(self, fail=False):
        self.fail, self.calls = fail, 0

    def assets(self, status):
        self.calls += 1
        if self.fail:
            raise RuntimeError("down")
        rows = {"active": [("BIG", "Big Corp", "NASDAQ"), ("THIN", "Thin Inc", "NYSE"),
                           ("OTCX", "Otc Co", "OTC"), ("TQQQ", "ProShares UltraPro QQQ 3X", "NASDAQ"),
                           ("BRK.B", "Berkshire", "NYSE"), ("ABCDW", "Abc Warrant", "NASDAQ")],
                "inactive": [("GONE", "Delisted Co", "NYSE")]}[status]
        return pd.DataFrame(rows, columns=["symbol", "name", "exchange"]).assign(status=status)

    def bars(self, symbols, timeframe, start, end):
        assert timeframe == "1Month"
        dv = {"BIG": 50e6, "GONE": 40e6, "THIN": 1e6, "TQQQ": 900e6, "BRK.B": 80e6}
        t = pd.date_range("2024-01-01", periods=3, freq="MS", tz="America/New_York")
        rows = [{"symbol": s, "t": tt, "o": 20, "h": 21, "l": 19, "c": 20, "vw": 20.0,
                 "v": dv[s] * 21 / 20.0, "n": 1} for s in symbols if s in dv for tt in t]
        return pd.DataFrame(rows)


def test_liquid_universe_keeps_delisted_and_drops_otc_leveraged_thin(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "sp500", lambda: ["AAPL"])
    syms, info = build.universe(C(), tmp_path, date(2024, 6, 1))
    assert set(syms) == {"AAPL", "BIG", "GONE", "BRK.B"}
    assert info["source"] == "alpaca_assets" and info["symbols"] == 4


def test_universe_is_cached_then_refreshed(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "sp500", lambda: ["AAPL"])
    c = C()
    build.universe(c, tmp_path, date(2024, 6, 1))
    build.universe(c, tmp_path, date(2024, 6, 10))
    assert c.calls == 2  # active + inactive once; the second call read the cache
    build.universe(c, tmp_path, date(2024, 7, 15))
    assert c.calls == 4  # older than config.UNIVERSE_REFRESH_DAYS: refetched


def test_universe_falls_back_to_sp500(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "sp500", lambda: ["AAPL", "MSFT"])
    syms, info = build.universe(C(fail=True), tmp_path, date(2024, 6, 1))
    assert syms == ["AAPL", "MSFT"] and info["source"] == "sp500_fallback"


def test_event_liquidity_uses_prior_days_only():
    d = pd.bdate_range("2024-01-02", periods=30)
    daily = pd.DataFrame({"symbol": "X", "date": d, "c": 10.0, "v": 1e5})
    daily.loc[29, "v"] = 1e9  # the gap day itself trades huge: must not qualify it
    ev = pd.DataFrame({"symbol": ["X"], "date": [d[29]], "prev_c": [10.0]})
    kept, n = build.liquid_events(ev, daily)
    assert kept.empty and n == 1
    daily["v"] = 3e6  # $30M a day before the gap
    kept, n = build.liquid_events(ev, daily)
    assert len(kept) == 1 and n == 0
    ev2 = ev.assign(prev_c=3.0)
    assert build.liquid_events(ev2, daily.assign(c=3.0, v=1e8))[0].empty  # under config.PRICE_MIN
