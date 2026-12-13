"""Run 49001240572 (2026-12-12): data.alpaca.markets stopped answering for ~20 minutes.
A ConnectTimeout escaped the client unretried, the SPY daily fetch crashed the build,
`| tee` hid the crash (the step went green), and evaluate then died on an empty table
with KeyError 'date'. Each layer below must fail softly or loudly, never silently."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import pytest
import requests
import yaml

from research_desk import alpaca, build, cli


class Resp:
    status_code, headers = 200, {}

    def json(self):
        return {"bars": {}, "next_page_token": None}


class FlakySession:
    """Raises `fails` connection errors, then answers 200."""

    def __init__(self, fails, exc=requests.exceptions.ConnectTimeout):
        self.fails, self.exc, self.calls = fails, exc, 0

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls += 1
        if self.calls <= self.fails:
            raise self.exc("connect timeout")
        return Resp()


@pytest.fixture(autouse=True)
def _fast(monkeypatch):
    monkeypatch.setattr(alpaca, "_headers", lambda: {})
    monkeypatch.setattr(alpaca.time, "sleep", lambda s: None)


def test_connection_errors_are_retried():
    s = FlakySession(3, requests.exceptions.ConnectionError)
    assert alpaca.Client(session=s)._get("/x", {}) == Resp().json()
    assert s.calls == 4


def test_connection_errors_exhaust_into_data_error():
    s = FlakySession(99)
    with pytest.raises(alpaca.DataError, match="retries exhausted"):
        alpaca.Client(session=s)._get("/x", {})


def test_spy_daily_failure_does_not_crash_build(tmp_path, monkeypatch):
    class C:
        def bars(self, *a, **k):
            raise alpaca.DataError("retries exhausted on /v2/stocks/bars")

    counts = build.update_spy(C(), tmp_path, date(2024, 1, 10))
    assert counts["daily_failed"] == 1
    assert counts["months_failed"] == counts["months_attempted"] > 0


def test_evaluate_on_empty_table_exits_cleanly(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_table", lambda full, stage="entry": pd.DataFrame())
    assert cli.main(["evaluate", "--window", "discovery"]) == 2
    assert "no feature table" in capsys.readouterr().err


def test_build_step_fails_when_build_crashes():
    wf = yaml.safe_load((Path(__file__).resolve().parents[2] / ".github/workflows/research_desk.yml").read_text())
    step = next(s for s in next(iter(wf["jobs"].values()))["steps"] if s.get("name") == "Build")
    assert "set -o pipefail" in step["run"]


def test_exhaustion_names_the_last_cause():
    # Run 49022218074 said only "retries exhausted": outage, rate limit or 5xx could not be told apart.
    with pytest.raises(alpaca.DataError, match="ConnectTimeout"):
        alpaca.Client(session=FlakySession(99))._get("/x", {})
