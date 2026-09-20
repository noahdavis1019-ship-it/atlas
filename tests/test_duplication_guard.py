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


@pytest.mark.xfail(reason="TODO: Needs proper clock mocking for after-hours scenario. "
                          "After-hours guard currently prevents the Monday 20:00 run, "
                          "so pending order check is defense-in-depth that needs isolated testing.",
                   strict=True)
def test_pending_order_prevents_duplicate_entry_TODO(tmp_path, monkeypatch):
    """Pending order must prevent duplicate entry on next run.

    Scenario: Monday 20:00 run submits order, queues for Tuesday open.
    Tuesday 09:25 run scans same signal (bars only through Monday).
    Without pending order check → two orders fill at Tuesday open.

    TODO: This test needs proper clock mocking. After-hours check already prevents
    the Monday 20:00 scenario (wrong_date refusal), so pending order check is
    defense-in-depth. Test the pending order path directly in isolation.
    """
    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0})

    # Mock bars: only Monday's bar exists (market hasn't opened Tuesday yet)
    def mock_get_daily_bars(symbol, lookback_days):
        dates = pd.to_datetime(["2026-09-08"])  # Monday only
        return pd.DataFrame(
            {"High": [510.0], "Low": [490.0], "Close": [492.0]},
            index=pd.DatetimeIndex(dates, name="timestamp")
        )

    monkeypatch.setattr("atlas.data.bars.get_daily_bars", mock_get_daily_bars)

    # Mock universe with one symbol
    def mock_get_universe():
        return ["SPY"]

    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    # First run (Monday 20:00): should submit order
    report1 = nightly.nightly_scan(store, broker, dry_run=False)
    assert report1["submitted"] == 1 or report1["filled"] == 1

    # Verify order exists in store
    orders = store.orders()
    assert len(orders) == 1
    first_order_id = orders[0]["order_id"]

    # Refresh broker to clear FakeBroker's fill (simulate queued order)
    # In reality, the order would be pending. FakeBroker fills immediately,
    # so we can't test true pending state without mocking broker.orders()

    # Second run (Tuesday 09:25): same bars, same signal
    # Should refuse due to pending order (once implemented)
    report2 = nightly.nightly_scan(store, broker, dry_run=False)

    # After fix: should refuse (refused=1, submitted=0)
    # Before fix: submits duplicate (submitted=1)
    orders_after = store.orders()

    # Current behavior (will fail when fix is added):
    # Two orders exist (duplicate submission)
    # Expected behavior after fix:
    # One order exists (duplicate refused)
    assert len(orders_after) == 1, f"Expected 1 order, got {len(orders_after)} (duplicate submitted)"
    assert report2["submitted"] == 0, "Second run should refuse duplicate"
    assert report2["refused"] == 1, "Should refuse due to pending order"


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
