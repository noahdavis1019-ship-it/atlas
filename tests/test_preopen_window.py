"""G-3: THE PRE-OPEN WINDOW

Cloud run fires at 07:00 ET (06:00 under EST), not 09:25.
Check every time guard against 06:00 and 07:00 ET on a trading day.

Rule-5: The window admits pre-open runs from previous close until 09:28 ET,
because the signal uses the previous session's completed bar and orders before
09:28 take the opening auction (docs/alpaca-facts.md).
"""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from atlas.execute.broker import FakeBroker
from atlas.picker.nightly import nightly_scan
from atlas.record.store import Store


def test_preopen_monday_0700_et_not_open_proceeds(tmp_path, monkeypatch):
    """Monday 07:00 ET, market not yet open → nightly proceeds to entries.

    Cloud run fires at 07:00 ET. Market opens at 09:30 ET, so is_open=False.
    This is pre-open (before 09:28), not after-hours.
    Should NOT be rejected by wrong_date guard.
    """
    # Monday 2026-09-21 07:00 ET (before market open)
    monday_0700_et = datetime(2026, 9, 21, 7, 0, 0, tzinfo=ZoneInfo("America/New_York"))

    broker = FakeBroker()
    broker.set_clock(monday_0700_et, is_open=False)

    # Mock empty universe to isolate time guard logic
    def mock_get_universe(broker):
        return [], {
            "panel": 0,
            "tradable_and_fractionable": 0,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 0
        }
    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    store = Store(tmp_path / "test.sqlite")
    report = nightly_scan(store, broker, dry_run=False)

    # Should proceed to entries (not refused by wrong_date)
    # evaluated=0 because universe is empty, but that's OK
    assert report["evaluated"] == 0
    assert report["refused"] == 0

    # Must NOT have wrong_date in reasons (that's the after-hours guard)
    reasons_str = " ".join(report["reasons"])
    assert "wrong_date" not in reasons_str, f"07:00 ET pre-open wrongly rejected: {report['reasons']}"


def test_preopen_monday_0600_et_not_open_proceeds(tmp_path, monkeypatch):
    """Monday 06:00 ET (EST winter time), market not yet open → proceeds.

    Cloud run fires at 06:00 ET under EST (winter). Market opens at 09:30 ET.
    This is pre-open (before 09:28), not after-hours.
    Should NOT be rejected by wrong_date guard.
    """
    # Monday 2026-01-05 06:00 ET (before market open, winter EST)
    monday_0600_et = datetime(2026, 1, 5, 6, 0, 0, tzinfo=ZoneInfo("America/New_York"))

    broker = FakeBroker()
    broker.set_clock(monday_0600_et, is_open=False)

    # Mock empty universe to isolate time guard logic
    def mock_get_universe(broker):
        return [], {
            "panel": 0,
            "tradable_and_fractionable": 0,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 0
        }
    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    store = Store(tmp_path / "test.sqlite")
    report = nightly_scan(store, broker, dry_run=False)

    # Should proceed to entries (not refused by wrong_date)
    assert report["evaluated"] == 0
    assert report["refused"] == 0

    # Must NOT have wrong_date in reasons
    reasons_str = " ".join(report["reasons"])
    assert "wrong_date" not in reasons_str, f"06:00 ET pre-open wrongly rejected: {report['reasons']}"


def test_preopen_monday_0928_et_not_open_proceeds(tmp_path, monkeypatch):
    """Monday 09:28 ET, market not yet open → proceeds (last minute before cutoff).

    Orders before 09:28 ET take the opening auction (alpaca-facts.md).
    This is the latest valid pre-open time.
    """
    # Monday 2026-09-21 09:28 ET (before market open)
    monday_0928_et = datetime(2026, 9, 21, 9, 28, 0, tzinfo=ZoneInfo("America/New_York"))

    broker = FakeBroker()
    broker.set_clock(monday_0928_et, is_open=False)

    # Mock empty universe
    def mock_get_universe(broker):
        return [], {
            "panel": 0,
            "tradable_and_fractionable": 0,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 0
        }
    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    store = Store(tmp_path / "test.sqlite")
    report = nightly_scan(store, broker, dry_run=False)

    # Should proceed (09:28 is before 09:30 cutoff)
    assert report["evaluated"] == 0
    assert report["refused"] == 0

    # Must NOT have wrong_date
    reasons_str = " ".join(report["reasons"])
    assert "wrong_date" not in reasons_str, f"09:28 ET pre-open wrongly rejected: {report['reasons']}"


def test_afterhours_monday_0930_et_refused(tmp_path, monkeypatch):
    """Monday 09:30 ET, market not yet open (delayed) → refused.

    At exactly 09:30 ET, if market is still closed (delayed open), this is
    past the 09:28 cutoff for opening auction participation.
    Should be rejected as after-hours.
    """
    # Monday 2026-09-21 09:30 ET (market open time, but is_open=False due to delay)
    monday_0930_et = datetime(2026, 9, 21, 9, 30, 0, tzinfo=ZoneInfo("America/New_York"))

    broker = FakeBroker()
    broker.set_clock(monday_0930_et, is_open=False)

    # Mock empty universe
    def mock_get_universe(broker):
        return [], {
            "panel": 0,
            "tradable_and_fractionable": 0,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 0
        }
    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    store = Store(tmp_path / "test.sqlite")
    report = nightly_scan(store, broker, dry_run=False)

    # Should be refused (09:30 is at/past the cutoff)
    assert report["refused"] == 1

    # Must have wrong_date in reasons
    reasons_str = " ".join(report["reasons"])
    assert "wrong_date" in reasons_str, f"09:30 ET not rejected: {report['reasons']}"


def test_afterhours_monday_1630_et_refused(tmp_path, monkeypatch):
    """Monday 16:30 ET, market closed after session → refused as after-hours.

    Market closed at 16:00 ET. A run at 16:30 ET is after-hours, not pre-open.
    Should be rejected by wrong_date guard.
    """
    # Monday 2026-09-21 16:30 ET (after market close)
    monday_1630_et = datetime(2026, 9, 21, 16, 30, 0, tzinfo=ZoneInfo("America/New_York"))

    broker = FakeBroker()
    broker.set_clock(monday_1630_et, is_open=False)

    # Mock empty universe
    def mock_get_universe(broker):
        return [], {
            "panel": 0,
            "tradable_and_fractionable": 0,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 0
        }
    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    store = Store(tmp_path / "test.sqlite")
    report = nightly_scan(store, broker, dry_run=False)

    # Should be refused as after-hours
    assert report["refused"] == 1

    # Must have wrong_date in reasons
    reasons_str = " ".join(report["reasons"])
    assert "wrong_date" in reasons_str, f"16:30 ET after-hours not rejected: {report['reasons']}"
