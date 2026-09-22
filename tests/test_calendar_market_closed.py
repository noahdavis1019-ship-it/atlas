"""T-1: Tests for calendar-based market_closed check.

Replaces hours_until_open > 24 heuristic which failed on Sunday after 09:30 ET
when next_open is <24h away (17.4h Sunday 16:05 ET → Monday 09:30 ET).
"""
from datetime import datetime, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest

from atlas.execute.broker import FakeBroker
from atlas.execute.types import Clock
from atlas.record.store import Store

try:
    from freezegun import freeze_time
    HAS_FREEZEGUN = True
except ImportError:
    HAS_FREEZEGUN = False


def _make_clock(is_open: bool, timestamp_str: str, next_open_str: str, next_close_str: str) -> Clock:
    """Helper to create Clock for tests."""
    from atlas.execute.types import _parse_iso
    return Clock(
        timestamp=_parse_iso(timestamp_str),
        is_open=is_open,
        next_open=_parse_iso(next_open_str),
        next_close=_parse_iso(next_close_str),
    )


def test_sunday_night_writes_candidates(tmp_path, monkeypatch):
    """Sunday 22:00 ET: market closed, not a trading day → writes candidates.

    U-4: Set broker._clock instead of mocking datetime.now().
    X-1: Mock bars to ensure signal_bar_date <= session date.
    """
    import pandas as pd
    from atlas.cli import cmd_scan
    from atlas.picker import candidates as candidates_module

    # Sunday 2026-09-20 22:00 ET
    sunday_et = datetime(2026, 9, 20, 22, 0, 0, tzinfo=ZoneInfo("America/New_York"))

    broker = FakeBroker()
    # U-4: Set broker clock instead of mocking datetime.now()
    broker._clock = Clock(
        timestamp=sunday_et.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=datetime(2026, 9, 22, 9, 30, 0, tzinfo=ZoneInfo("America/New_York")),  # Monday
        next_close=datetime(2026, 9, 22, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )

    # X-1: Mock bars to return data only through Friday 2026-09-18 (last trading day before Sunday)
    # This ensures signal_bar_date is valid (<= session date)
    def mock_get_bars(syms, lookback_days):
        # Return 25 business days of data ending Friday 2026-09-18
        dates = pd.date_range(start="2026-08-15", end="2026-09-18", freq="B")
        # Make last bar oversold to trigger signal
        highs = [102.0] * len(dates)
        lows = [99.0] * len(dates)
        closes = [100.0] * len(dates)
        lows[-1] = 80.0
        closes[-1] = 80.5

        bars = {}
        for sym in syms[:3]:  # Just mock a few symbols to keep test fast
            df = pd.DataFrame({
                "Open": [100.0] * len(dates),
                "High": highs,
                "Low": lows,
                "Close": closes,
                "Volume": [1_000_000] * len(dates)
            }, index=dates)
            bars[sym] = df
        return bars
    monkeypatch.setattr("atlas.data.bars.get_daily_bars_batch", mock_get_bars)

    # Patch record_candidates to write to tmp_path
    original_record = candidates_module.record_candidates
    def patched_record(evaluated, entered, session, base_dir="candidates"):
        return original_record(evaluated, entered, session, base_dir=tmp_path / "candidates")
    monkeypatch.setattr(candidates_module, "record_candidates", patched_record)

    store = Store(tmp_path / "atlas.db")
    result = cmd_scan(store, broker)

    # Should write candidates (market_closed=True on Sunday)
    assert result == 0  # Scanner returns 0 for success even when market closed

    # Verify candidates directory was created with files
    cand_dir = tmp_path / "candidates" / "2026-09-20"
    assert cand_dir.exists()
    assert len(list(cand_dir.glob("*.md"))) > 0


def test_weekday_evening_writes_nothing(tmp_path, monkeypatch):
    """Weekday 20:00 ET: market closed but IS a trading day → writes nothing.

    U-4: Set broker._clock instead of mocking datetime.now().
    """
    from atlas.cli import cmd_scan

    # Monday 2026-09-21 20:00 ET (after market close)
    monday_et = datetime(2026, 9, 21, 20, 0, 0, tzinfo=ZoneInfo("America/New_York"))

    broker = FakeBroker()
    # U-4: Set broker clock instead of mocking datetime.now()
    broker._clock = Clock(
        timestamp=monday_et.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=datetime(2026, 9, 22, 9, 30, 0, tzinfo=ZoneInfo("America/New_York")),  # Tuesday
        next_close=datetime(2026, 9, 22, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )

    store = Store(tmp_path / "atlas.db")
    result = cmd_scan(store, broker)

    # Should NOT write candidates (market_closed=False on trading day)
    assert result == 0  # Scanner returns 0 for success

    # No candidates directory should be created
    assert not (tmp_path / "candidates").exists()


def test_as_of_accepts_holiday(tmp_path, monkeypatch):
    """--as-of with holiday date (weekday when market closed) → accepted."""
    import pandas as pd
    from atlas.cli import cmd_scan
    from atlas.picker import candidates as candidates_module

    # Create a custom FakeBroker that treats 2026-07-03 (Friday before July 4th) as closed
    class HolidayBroker(FakeBroker):
        def is_trading_day(self, date_str: str) -> bool:
            # July 3, 2026 is a holiday (observed for July 4th)
            if date_str == "2026-07-03":
                return False
            return super().is_trading_day(date_str)

    broker = HolidayBroker()
    store = Store(tmp_path / "atlas.db")

    # Mock bars to return data through last trading day before holiday (2026-07-02)
    def mock_get_bars(syms, lookback_days):
        # Return business days ending 2026-07-02 (Wednesday before July 3rd holiday)
        dates = pd.date_range(start="2026-06-01", end="2026-07-02", freq="B")
        # Make last bar oversold to trigger signal
        highs = [102.0] * len(dates)
        lows = [99.0] * len(dates)
        closes = [100.0] * len(dates)
        lows[-1] = 80.0
        closes[-1] = 80.5

        bars = {}
        for sym in syms[:3]:  # Mock a few symbols to keep test fast
            df = pd.DataFrame({
                "Open": [100.0] * len(dates),
                "High": highs,
                "Low": lows,
                "Close": closes,
                "Volume": [1_000_000] * len(dates)
            }, index=dates)
            bars[sym] = df
        return bars
    monkeypatch.setattr("atlas.data.bars.get_daily_bars_batch", mock_get_bars)

    # Patch record_candidates to write to tmp_path
    original_record = candidates_module.record_candidates
    def patched_record(evaluated, entered, session, base_dir="candidates"):
        return original_record(evaluated, entered, session, base_dir=tmp_path / "candidates")
    monkeypatch.setattr(candidates_module, "record_candidates", patched_record)

    # Should accept --as-of for holiday (not a trading day)
    result = cmd_scan(store, broker, as_of="2026-07-03")

    # Should write candidates (market_closed=True for holiday)
    assert result == 0  # Scanner returns 0 for success

    # Verify candidates were written
    cand_dir = tmp_path / "candidates" / "2026-07-03"
    assert cand_dir.exists()
    assert len(list(cand_dir.glob("*.md"))) > 0


def test_as_of_rejects_weekday(tmp_path):
    """--as-of with weekday trading day → rejected."""
    from atlas.cli import cmd_scan

    broker = FakeBroker()
    store = Store(tmp_path / "atlas.db")

    # Monday 2026-09-21 is a trading day
    result = cmd_scan(store, broker, as_of="2026-09-21")

    # Should reject --as-of for trading day
    assert result == 1  # Exit code 1 for error
    # Error message printed to stdout (checked manually)


def test_nightly_skips_sunday(tmp_path):
    """atlas nightly on Sunday → skips entirely with market_closed reason.

    U-4: Set fake's clock to Sunday 22:00 ET, no freezegun.
    """
    from atlas.picker.nightly import nightly_scan

    # Sunday 2026-09-20 22:00 ET
    sunday_et = datetime(2026, 9, 20, 22, 0, 0, tzinfo=ZoneInfo("America/New_York"))

    broker = FakeBroker()
    # U-4: Set broker clock instead of using freezegun
    broker._clock = Clock(
        timestamp=sunday_et.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=datetime(2026, 9, 22, 9, 30, 0, tzinfo=ZoneInfo("America/New_York")),  # Monday
        next_close=datetime(2026, 9, 22, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )

    store = Store(tmp_path / "atlas.db")
    report = nightly_scan(store, broker)

    # Should skip with market_closed reason
    assert len(report["reasons"]) > 0
    assert "market_closed" in report["reasons"][0]
    assert report["submitted"] == 0
    assert report["evaluated"] == 0  # Skipped before evaluation


def test_nightly_runs_monday_morning(tmp_path, monkeypatch):
    """atlas nightly on Monday 09:25 ET → runs normally.

    U-4: Set fake's clock to Monday 09:25 ET, no freezegun.
    """
    from atlas.picker.nightly import nightly_scan

    # Monday 2026-09-21 09:25 ET (before open)
    monday_et = datetime(2026, 9, 21, 9, 25, 0, tzinfo=ZoneInfo("America/New_York"))

    broker = FakeBroker()
    # U-4: Set broker clock instead of using freezegun
    broker._clock = Clock(
        timestamp=monday_et.astimezone(ZoneInfo("UTC")),
        is_open=False,  # Market not yet open at 09:25
        next_open=datetime(2026, 9, 21, 9, 30, 0, tzinfo=ZoneInfo("America/New_York")),
        next_close=datetime(2026, 9, 21, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )

    # H-5: Mock empty universe so test expects evaluated=0
    def mock_get_universe(broker):
        return [], {"panel": 0, "tradable_and_fractionable": 0, "snapshot_fetch_failed": 0, "below_floors": 0, "above_floors": 0}
    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    store = Store(tmp_path / "atlas.db")
    report = nightly_scan(store, broker)

    # Should NOT skip (Monday is a trading day)
    assert report.get("evaluated", 0) == 0  # Ran but found nothing (no universe loaded)
    # No market_closed reason
    assert not any("market_closed" in r for r in report["reasons"])
