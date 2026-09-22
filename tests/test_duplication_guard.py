"""Test guards against duplicate order submission.

V2-013 Part A corrections: Entry must check for pending orders, not just positions.
"""
from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from atlas.execute.broker import FakeBroker, new_client_order_id
from atlas.picker import nightly
from atlas.record.store import Store


@pytest.mark.skip(reason="G-2: Superseded by test_idempotency.py. "
                         "Original scenario (Monday 20:00 run) blocked by after-hours guard. "
                         "Idempotency now via broker.orders() check (rule 1), tested in test_idempotency.py.")
def test_pending_order_prevents_duplicate_entry_SUPERSEDED(tmp_path, monkeypatch):
    """SUPERSEDED: Original pending order test scenario.

    G-2 Implementation: Idempotency achieved via broker.orders() check (reading Alpaca's
    orders API, not local store). This satisfies rule 1: Alpaca is source of truth.

    Original scenario: Monday 20:00 run → Tuesday 09:25 run.
    Already blocked by after-hours guard (line 115-129 of nightly.py).

    Proper idempotency test coverage in tests/test_idempotency.py:
    - test_nightly_twice_same_session_refuses_duplicate_entry (fresh runner scenario)
    - test_exit_twice_same_session_refuses_duplicate_exit (exit idempotency)
    """
    # Test body removed - functionality tested in test_idempotency.py
    pass


def test_late_run_refuses_via_date_check(tmp_path, monkeypatch):
    """Run date != schedule date must refuse entry (prevents shifted execution).

    Scenario: Scheduled for Monday, laptop wakes Tuesday.
    date.today() = Tuesday, but intended run date was Monday.
    Refuse to prevent scanning Tuesday's close instead of Monday's.
    """
    from datetime import datetime as real_datetime
    from atlas.execute.types import Clock

    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0})

    # Mock clock: market closed (after hours Tuesday)
    tuesday_et = real_datetime(2026, 9, 9, 20, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    wednesday_et = real_datetime(2026, 9, 10, 9, 30, 0, tzinfo=ZoneInfo("America/New_York"))

    mock_clock = Clock(
        timestamp=tuesday_et.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=wednesday_et,
        next_close=real_datetime(2026, 9, 9, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )

    monkeypatch.setattr(broker, "clock", lambda: mock_clock)

    # Mock date.today() to return Tuesday (one day late)
    class MockDate(date):
        @classmethod
        def today(cls):
            return date(2026, 9, 9)  # Tuesday (should be Monday 9/8)

    monkeypatch.setattr("atlas.data.bars.date", MockDate)

    # Mock bars
    def mock_get_daily_bars(symbol, lookback_days):
        dates = pd.to_datetime(["2026-09-08", "2026-09-09"])  # Mon, Tue
        return pd.DataFrame(
            {"High": [510.0] * 2, "Low": [490.0] * 2, "Close": [492.0] * 2},
            index=pd.DatetimeIndex(dates, name="timestamp")
        )

    monkeypatch.setattr("atlas.data.bars.get_daily_bars", mock_get_daily_bars)

    # Mock universe
    def mock_get_universe():
        return ["SPY"]

    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    # Run should refuse due to date mismatch
    # Schedule says Monday, date.today() says Tuesday
    report = nightly.nightly_scan(store, broker, dry_run=False)

    # After fix: refused=1, reasons contains "wrong_date"
    # Before fix: evaluates and may submit
    assert report["refused"] == 1, "Should refuse when run date != schedule date"
    assert any("wrong_date" in r or "schedule" in r for r in report["reasons"]), \
        "Refusal reason should mention schedule/date mismatch"
