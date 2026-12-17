"""Earnings flag from SEC 8-K Item 2.02 acceptance times (earnings.py). No network: filings
are passed in. Rule (event desk): results accepted in [prior session 16:00 ET, event day
09:30 ET) make the gap an earnings gap."""
from __future__ import annotations

import numpy as np
import pandas as pd

from research_desk import earnings as E


def _f(ts_utc, form="8-K", items="2.02,9.01"):
    return {"accepted": pd.Timestamp(ts_utc, tz="UTC"), "form": form, "items": items}


FILINGS = {
    # after the close the evening before (16:05 EDT = 20:05Z)
    "AAA": [_f("2024-07-29T20:05:00Z"), _f("2024-04-29T20:05:00Z")],
    # pre-open on the day (07:00 EDT = 11:00Z), and one after the open on another day
    "BBB": [_f("2024-07-30T11:00:00Z"), _f("2024-10-30T14:00:00Z")],
    # an 8-K that is not results (8.01) right before the open
    "CCC": [_f("2024-07-30T11:00:00Z", items="8.01"), _f("2024-04-01T11:00:00Z")],
    # foreign issuer: 6-K only, never a 2.02
    "DDD": [_f("2024-07-30T11:00:00Z", form="6-K", items="")],
}


def test_window_rule():
    ev = pd.DataFrame({"symbol": ["AAA", "BBB", "BBB", "CCC", "DDD", "EEE"],
                       "date": pd.to_datetime(["2024-07-30", "2024-07-30", "2024-10-30",
                                               "2024-07-30", "2024-07-30", "2024-07-30"]),
                       "prev_date": pd.to_datetime(["2024-07-29"] * 2 + ["2024-10-29"] + ["2024-07-29"] * 3)})
    out = E.flag(ev, FILINGS)
    got = dict(zip(zip(out["symbol"], out["date"].dt.strftime("%m-%d")), out["earn_8k"]))
    assert got[("AAA", "07-30")] == 1      # after-close report the evening before
    assert got[("BBB", "07-30")] == 1      # pre-open report
    assert got[("BBB", "10-30")] == 0      # accepted 10:00 ET: after the open, not this gap's cause
    assert got[("CCC", "07-30")] == 0      # a reporting company, but that 8-K is not results
    assert np.isnan(got[("DDD", "07-30")])  # no 2.02 ever: can't tell (6-K filer)
    assert np.isnan(got[("EEE", "07-30")])  # no filings (ETF / no CIK)


def test_window_crosses_a_weekend():
    ev = pd.DataFrame({"symbol": ["AAA"], "date": pd.to_datetime(["2024-08-05"]),
                       "prev_date": pd.to_datetime(["2024-08-02"])})
    fil = {"AAA": [_f("2024-08-03T14:00:00Z"), _f("2024-01-01T12:00:00Z")]}  # Saturday release
    assert E.flag(ev, fil)["earn_8k"].iloc[0] == 1


def test_ticker_normalization_and_submissions_parse():
    assert E.sec_ticker("BRK.B") == "BRK-B"
    sub = {"filings": {"recent": {"form": ["8-K", "10-Q", "8-K"],
                                  "acceptanceDateTime": ["2024-07-29T20:05:00.000Z",
                                                         "2024-07-29T20:06:00.000Z",
                                                         "2024-05-01T12:00:00.000Z"],
                                  "items": ["2.02,9.01", "", "5.07"]}, "files": []}}
    rows = E.parse_submissions(sub)
    assert [r["form"] for r in rows] == ["8-K", "8-K"]  # only 8-K / 6-K kept
    assert rows[0]["accepted"] == pd.Timestamp("2024-07-29T20:05:00Z")


def test_agrees_with_web_tags_where_both_exist():
    ev = pd.DataFrame({"symbol": ["AAA", "BBB"], "date": pd.to_datetime(["2024-07-30", "2024-07-30"]),
                       "prev_date": pd.to_datetime(["2024-07-29", "2024-07-29"])})
    tags = pd.DataFrame({"symbol": ["AAA", "BBB"], "date": pd.to_datetime(["2024-07-30"] * 2),
                         "web_cat": ["earnings", "guidance"]})
    rep = E.agreement(E.flag(ev, FILINGS), tags)
    assert rep["both"] == 2 and rep["tp"] == 1 and rep["fp"] == 1 and rep["fn"] == 0


class _Resp:
    def __init__(self, js):
        self._js = js

    def raise_for_status(self):
        pass

    def json(self):
        return self._js


class _FakeSec:
    """Full-text search hits: one company whose display name tags the ticker, one that only
    mentions it in a release."""
    def __init__(self):
        self.calls = 0

    def get(self, url, params=None, timeout=None):
        self.calls += 1
        hits = [{"_source": {"ciks": ["0000032604"], "display_names": ["EMERSON ELECTRIC CO  (EMR)  (CIK 0000032604)"]}}] * 3 + \
               [{"_source": {"ciks": ["0001897982"], "display_names": ["Aspen Technology, Inc.  (AZPN)  (CIK 0001897982)"]}}]
        return _Resp({"hits": {"hits": hits if "AZPN" in params["q"] else []}})


def test_cik_fallback_picks_the_tagged_company_and_caches_misses(tmp_path):
    s = _FakeSec()
    got = E.resolve_missing(s, ["AZPN", "CADE"], tmp_path, today=pd.Timestamp("2026-12-17").date())
    assert got == {"AZPN": 1897982}  # not Emerson, which only mentioned AZPN
    calls = s.calls
    again = E.resolve_missing(s, ["AZPN", "CADE"], tmp_path, today=pd.Timestamp("2026-12-18").date())
    assert again == {"AZPN": 1897982} and s.calls == calls  # cached hit and cached miss
    later = E.resolve_missing(s, ["CADE"], tmp_path, today=pd.Timestamp("2027-02-01").date())
    assert later == {} and s.calls == calls + 1  # a miss is retried after MISS_RETRY_DAYS
