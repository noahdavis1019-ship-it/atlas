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


def test_pending_order_prevents_duplicate_entry(tmp_path, monkeypatch):
    """Pending order must prevent duplicate entry on next run.

    Scenario: Monday 09:25 run submits order. Second run same session (late trigger
    or manual re-run) must detect existing order and refuse with already_entered_this_session.

    G-2c: Restored from d52c982^. Original scenario (Monday 20:00 → Tuesday 09:25) was
    blocked by after-hours guard. Updated to Monday 09:25 → Monday 09:25 (same session).
    Idempotency via broker.orders() check (rule 1: Alpaca is source of truth).
    """
    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0})

    # Set clock to Monday 09:25 ET (before market open)
    from datetime import datetime
    from zoneinfo import ZoneInfo
    monday_0925 = datetime(2026, 9, 21, 9, 25, 0, tzinfo=ZoneInfo("America/New_York"))
    broker.set_clock(monday_0925, is_open=False)

    # Mock bars: only Monday's bar exists
    def mock_get_daily_bars_batch(symbols, lookback_days):
        dates = pd.to_datetime([f"2026-09-{d:02d}" for d in range(1, 21)])  # 20 days for Williams %R
        # Create oversold condition: Williams %R < -95
        # HH=510, LL=490, Close=490.5 → ((510-490.5)/(510-490))*-100 = -97.5
        return {
            "SPY": pd.DataFrame({
                "High": [510.0] * 20,
                "Low": [490.0] * 20,
                "Close": [500.0] * 19 + [490.5],  # Last bar oversold
                "Volume": [1_000_000] * 20,
            }, index=pd.DatetimeIndex(dates, name="timestamp"))
        }

    monkeypatch.setattr("atlas.data.bars.get_daily_bars_batch", mock_get_daily_bars_batch)

    # Mock universe with one symbol
    def mock_get_universe(broker):
        return ["SPY"], {
            "panel": 1,
            "tradable_and_fractionable": 1,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 1,
        }

    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    # First run (Monday 09:25): should submit order
    report1 = nightly.nightly_scan(store, broker, dry_run=False)
    assert report1["submitted"] == 1 or report1["filled"] == 1, \
        f"First run should submit, got {report1}"

    # Verify order exists in broker
    orders = broker.orders()
    assert len(orders) == 1, f"Should have 1 order, got {len(orders)}"
    first_order_id = orders[0].order_id

    # Second run (same session): same bars, same signal
    # Should refuse due to existing order from broker.orders() check
    report2 = nightly.nightly_scan(store, broker, dry_run=False)

    # After G-2 fix: should refuse (refused=1, submitted=0)
    orders_after = broker.orders()

    # Expected behavior: One order exists (duplicate refused)
    assert len(orders_after) == 1, f"Expected 1 order, got {len(orders_after)} (duplicate submitted)"
    assert report2["submitted"] == 0, f"Second run should refuse duplicate, got {report2}"
    assert report2["refused"] >= 1, "Should refuse due to existing order"
    assert any("already_entered_this_session" in r for r in report2.get("reasons", [])), \
        f"Should refuse with already_entered_this_session, got reasons: {report2.get('reasons')}"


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
