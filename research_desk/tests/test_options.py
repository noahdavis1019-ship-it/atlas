"""Option flow: call vs put volume around a gap (Noah's confluence: a +5% gap with more
calls than puts). Fake HTTP / fake client only; no network."""
from __future__ import annotations

import json
import math
from datetime import date

import numpy as np
import pandas as pd
import pytest

from research_desk import alpaca, build, config, features as F, options
from research_desk.alpaca import NY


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


def test_option_contracts_listed_from_reference_endpoint_with_paging():
    s = FakeSession([
        {"option_contracts": [{"symbol": "AAA240315C00100000", "type": "call", "strike_price": "100",
                               "expiration_date": "2024-03-15"}], "next_page_token": "x"},
        {"option_contracts": [{"symbol": "AAA240315P00095000", "type": "put", "strike_price": "95",
                               "expiration_date": "2024-03-15"}], "next_page_token": None},
    ])
    df = alpaca.Client(session=s).option_contracts("AAA", date(2024, 3, 5), date(2024, 4, 4), 85, 115, "inactive")
    assert list(df["type"]) == ["call", "put"] and list(df["symbol"])[1] == "AAA240315P00095000"
    url, p = s.calls[0]
    assert url.endswith("/v2/options/contracts") and "paper-api" in url
    assert p["underlying_symbols"] == "AAA" and p["status"] == "inactive"
    assert p["strike_price_gte"] == 85 and p["expiration_date_lte"] == "2024-04-04"
    assert s.calls[1][1]["page_token"] == "x"


def test_option_bars_multi_symbol():
    s = FakeSession([{"bars": {"C1": [{"t": "2024-03-05T14:31:00Z", "o": 1, "h": 1, "l": 1, "c": 1, "v": 10}],
                               "P1": [{"t": "2024-03-05T14:32:00Z", "o": 1, "h": 1, "l": 1, "c": 1, "v": 4}]},
                      "next_page_token": None}])
    df = alpaca.Client(session=s).option_bars(["C1", "P1"], "1Min", pd.Timestamp("2024-03-05 09:30", tz=NY),
                                              pd.Timestamp("2024-03-05 09:45", tz=NY))
    assert "/v1beta1/options/bars" in s.calls[0][0]
    assert dict(zip(df["symbol"], df["v"])) == {"C1": 10, "P1": 4}


class FakeOptClient:
    """Two calls and one put; minute bars in and after the first 15 minutes."""
    def __init__(self):
        self.calls = []

    def option_contracts(self, und, exp_gte, exp_lte, k_lo, k_hi, status):
        self.calls.append(("contracts", status))
        if status == "active":
            return pd.DataFrame(columns=["symbol", "type", "strike", "expiration"])
        return pd.DataFrame({"symbol": ["C1", "C2", "P1"], "type": ["call", "call", "put"],
                             "strike": [100.0, 105.0, 95.0], "expiration": ["2024-03-15"] * 3})

    def option_bars(self, syms, timeframe, start, end):
        self.calls.append(("bars", timeframe))
        if timeframe == "1Day":  # previous session
            return pd.DataFrame({"symbol": ["C1", "P1"], "t": [start, start], "v": [30.0, 60.0]})
        t0 = pd.Timestamp("2024-03-05 09:31", tz=NY)
        return pd.DataFrame({"symbol": ["C1", "C2", "P1", "C1"],
                             "t": [t0, t0, t0, pd.Timestamp("2024-03-05 09:45", tz=NY)],
                             "v": [50.0, 30.0, 20.0, 999.0]})


def test_flow_counts_calls_and_puts_known_by_0945():
    c = FakeOptClient()
    raw = options.flow(c, "AAA", pd.Timestamp("2024-03-05"), pd.Timestamp("2024-03-04"), 100.0)
    assert raw == {"contracts": 3, "prev_call_v": 30.0, "prev_put_v": 60.0, "or15_call_v": 80.0, "or15_put_v": 20.0}


def test_features_from_flow():
    raw = {"contracts": 3, "prev_call_v": 30.0, "prev_put_v": 60.0, "or15_call_v": 80.0, "or15_put_v": 20.0}
    f = options.features(raw, gap_dir=-1)
    assert f["or15_opt_cp"] == pytest.approx(math.log(81 / 21), rel=1e-3)
    assert f["or15_opt_cp_with_gap"] == pytest.approx(-f["or15_opt_cp"])
    assert f["pre_opt_cp_prev"] == pytest.approx(math.log(31 / 61), rel=1e-3)
    assert f["or15_opt_vol_rel"] == pytest.approx(100 / 90, rel=1e-3)
    assert all(np.isnan(v) for v in options.features(None, 1).values())
    assert all(np.isnan(v) for v in options.features({"contracts": 0}, 1).values())


def test_fetch_option_flow_caches_budget_and_skips_before_history(tmp_path):
    ev = pd.DataFrame({"symbol": ["AAA", "AAA", "BBB"],
                       "date": pd.to_datetime(["2024-01-10", "2024-03-05", "2024-03-05"]),
                       "prev_date": pd.to_datetime(["2024-01-09", "2024-03-04", "2024-03-04"]),
                       "prev_c": [100.0, 100.0, 50.0]})
    c = FakeOptClient()
    n = build.fetch_option_flow(c, ev, tmp_path, budget=1, today=date(2024, 3, 6))
    assert n["before_history"] == 1 and n["succeeded"] == 1 and n["deferred_budget"] == 1
    saved = json.loads(build.option_path(tmp_path, "AAA", "2024-03-05").read_text())
    assert saved["or15_call_v"] == 80.0
    again = build.fetch_option_flow(c, ev, tmp_path, budget=5, today=date(2024, 3, 6))
    assert again["succeeded"] == 1  # only BBB left; AAA is cached


def test_option_columns_known_at_their_decision():
    cols = ["or15_opt_cp", "pre_opt_cp_prev"]
    assert set(cols) <= F.allowed_columns("or15", cols)
    assert F.allowed_columns("open", cols) & set(cols) == {"pre_opt_cp_prev"}


def test_fetch_option_flow_stops_at_time_cap(tmp_path):
    ev = pd.DataFrame({"symbol": ["AAA", "BBB"], "date": pd.to_datetime(["2024-03-05"] * 2),
                       "prev_date": pd.to_datetime(["2024-03-04"] * 2), "prev_c": [100.0, 50.0]})
    n = build.fetch_option_flow(FakeOptClient(), ev, tmp_path, budget=10, today=date(2024, 3, 6), max_seconds=0)
    assert n["attempted"] == 0 and n["deferred_time"] == 2


def test_zero_option_volume_is_missing_not_balanced():
    # AAPL 2024-02-02 came back with no option bars: a data hole, not calls == puts.
    raw = {"contracts": 40, "prev_call_v": 0.0, "prev_put_v": 0.0, "or15_call_v": 0.0, "or15_put_v": 0.0}
    assert all(np.isnan(v) for v in options.features(raw, 1).values())
    raw2 = {"contracts": 40, "prev_call_v": 0.0, "prev_put_v": 0.0, "or15_call_v": 5.0, "or15_put_v": 1.0}
    f = options.features(raw2, 1)
    assert np.isnan(f["pre_opt_cp_prev"]) and np.isnan(f["or15_opt_vol_rel"]) and f["or15_opt_cp"] > 0
