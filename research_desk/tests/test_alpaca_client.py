"""Alpaca client: SIP end clamp and no silent IEX fallback. Fake HTTP session only."""
from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import pytest

from research_desk import alpaca


class FakeResp:
    def __init__(self, status, js=None):
        self.status_code, self._js, self.headers = status, js or {}, {}

    def json(self):
        return self._js


class FakeSession:
    def __init__(self, statuses):
        self.statuses, self.calls = list(statuses), []

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append(dict(params))
        st = self.statuses.pop(0)
        return FakeResp(st, {"bars": {}, "next_page_token": None})


@pytest.fixture(autouse=True)
def _no_creds(monkeypatch):
    monkeypatch.setattr(alpaca, "_headers", lambda: {})


def test_end_clamped_16_minutes_before_now():
    s = FakeSession([200])
    alpaca.Client(session=s).bars(["AAA"], "1Day", datetime(2024, 1, 2), datetime.now() + timedelta(days=1))
    end = pd.Timestamp(s.calls[0]["end"])
    assert end <= pd.Timestamp.now(tz="UTC") - pd.Timedelta(minutes=15)


def test_403_raises_instead_of_switching_feed():
    s = FakeSession([403, 200])
    with pytest.raises(alpaca.DataError, match="not mixing feeds"):
        alpaca.Client(session=s).bars(["AAA"], "1Day", datetime(2024, 1, 2), datetime(2024, 2, 1))
    assert [c["feed"] for c in s.calls] == ["sip"]


def test_option_quotes_latest_parses_bid_ask_and_asks_the_indicative_feed():
    class S:
        def __init__(self):
            self.calls = []

        def get(self, url, params=None, headers=None, timeout=None):
            self.calls.append((url, dict(params)))
            return FakeResp(200, {"quotes": {"SPY270126P00135000": {"bp": 1.0, "ap": 1.1, "t": "2027-01-05T20:30:00Z"},
                                             "SPY270126P00131000": {"bp": 0.4, "ap": 0.5, "t": "2027-01-05T20:30:00Z"}}})
    s = S()
    q = alpaca.Client(session=s).option_quotes_latest(["SPY270126P00135000", "SPY270126P00131000"])
    assert sorted(q["symbol"]) == ["SPY270126P00131000", "SPY270126P00135000"]
    assert q.set_index("symbol").at["SPY270126P00135000", "ask"] == 1.1
    url, params = s.calls[0]
    assert url.endswith("/v1beta1/options/quotes/latest") and params["feed"] == "indicative"
