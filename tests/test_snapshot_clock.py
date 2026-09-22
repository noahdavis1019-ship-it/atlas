"""H-1: Snapshot timestamp must use broker clock (same lesson as U-4).

Test that snapshot.taken_at uses broker.clock().timestamp, not wall-clock.
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from atlas.execute import stocks
from atlas.record import reconcile


def test_fill_after_snapshot_counted_as_fill_since_snapshot(store, broker):
    """Fill stamped AFTER snapshot (both using broker clock) → fills_since_snapshot=1, drift=0.

    Defect before H-1 fix: snapshot.taken_at used wall-clock (datetime.now()),
    fill.filled_at used broker clock. Wall-clock >> broker clock in tests,
    so fill appeared BEFORE snapshot → fills_since_snapshot=0 → false drift.
    """
    # Snapshot at Monday 10:00 AM
    monday_1000 = datetime(2026, 9, 21, 10, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    broker.set_clock(monday_1000, is_open=True)

    reconcile.sync(store, broker)

    # Advance clock 5 minutes, enter position (fill at 10:05 AM, AFTER snapshot at 10:00 AM)
    monday_1005 = monday_1000 + timedelta(minutes=5)
    broker.set_clock(monday_1005, is_open=True)

    out = stocks.enter(store, broker, "SPY", notional=10.0)
    assert out.filled, out.text()

    # Reconcile: fill is AFTER snapshot → fills_since_snapshot=1, drift=0
    r = reconcile.reconcile(store, broker)
    assert r.facts["fills_since_snapshot"] == 1, \
        f"Expected 1 fill since snapshot, got {r.facts['fills_since_snapshot']}. " \
        f"Fill timestamp should be AFTER snapshot timestamp (both using broker clock). Report: {r.text()}"
    assert r.ok, f"Expected no drift, fill is after snapshot. Report: {r.text()}"
