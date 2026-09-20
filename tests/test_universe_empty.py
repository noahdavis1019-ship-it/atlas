"""Test V2-018: Empty universe is a hard failure.

evaluated: 0 with no denominator is indistinguishable from "nothing crossed threshold."
The run must refuse to proceed on empty universe, record universe_empty, return nonzero,
and surface on atlas front like CRASHED/DRIFT.
"""
from __future__ import annotations

from datetime import datetime as real_datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from atlas import cli
from atlas.execute.broker import FakeBroker
from atlas.execute.types import Clock
from atlas.record.store import Store


def test_empty_universe_hard_failure(tmp_path, monkeypatch, capsys):
    """Empty universe must exit nonzero and record universe_empty.

    Forces universe.get_universe() to return 0 symbols.
    Asserts run exits 1, run detail contains universe_empty=1,
    and atlas front displays UNIVERSE_EMPTY.
    """
    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={})

    # Mock clock to avoid lateness guard (run before 09:30 ET)
    mock_time = real_datetime(2026, 9, 14, 9, 25, 0, tzinfo=ZoneInfo("America/New_York"))
    mock_clock = Clock(
        timestamp=mock_time.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=real_datetime(2026, 9, 14, 9, 30, 0, tzinfo=ZoneInfo("America/New_York")),
        next_close=real_datetime(2026, 9, 14, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )
    monkeypatch.setattr(broker, "clock", lambda: mock_clock)

    # Force universe to return 0 symbols (simulates snapshot fetch failure)
    # V2-018 Part 2: Separate fetch_failed from below_floor (Rule 6)
    def mock_get_universe(broker):
        return [], {
            "panel": 501,
            "tradable_and_fractionable": 498,
            "snapshot_fetch_failed": 498,  # All symbols failed to fetch
            "below_floors": 0,
            "above_floors": 0
        }

    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    # Mock datetime.now() to return our mock time (prevents after-hours guard from firing)
    # The after-hours guard calls datetime.now(tzinfo) which would get real system time
    with patch('datetime.datetime') as mock_datetime:
        # Make datetime.now() return our mocked time
        mock_datetime.now.return_value = mock_time.astimezone(ZoneInfo("UTC"))
        # Preserve other datetime functionality
        mock_datetime.side_effect = lambda *args, **kw: real_datetime(*args, **kw)

        # Run nightly
        exit_code = cli.cmd_nightly(store, broker, dry_run=False)

    # Assert: exit code is 1 (failure)
    assert exit_code == 1, "Empty universe must exit nonzero"

    # Check run detail
    runs = store.runs("nightly", 1)
    assert len(runs) == 1
    import json
    detail = json.loads(runs[0]["detail"])

    assert detail["universe_empty"] == 1, "Run detail must record universe_empty=1"
    assert detail["evaluated"] == 0, "Evaluated count must be 0"
    assert "universe_empty" in detail["reasons"][0], "Reasons must contain universe_empty"

    # Check atlas front output
    cli.cmd_front(store, broker=None)
    out = capsys.readouterr().out

    assert "UNIVERSE_EMPTY" in out, "atlas front must show UNIVERSE_EMPTY"
    assert "all 498 symbols failed snapshot fetch" in out, "Front must show fetch failure as root cause (Rule 6)"


def test_asset_filter_failed_hard_failure(tmp_path, monkeypatch, capsys):
    """AssetFilterError must exit nonzero and record asset_filter_failed.

    V2-018 Part 5: Asset filter failure (tradable/fractionable check fails) must return
    nonzero exit code and surface on atlas front, just like universe_empty.

    A zero with no denominator is indistinguishable from "nothing crossed threshold."
    """
    from atlas.execute.types import AssetFilterError

    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={})

    # Mock clock to avoid lateness guard
    mock_time = real_datetime(2026, 9, 14, 9, 25, 0, tzinfo=ZoneInfo("America/New_York"))
    mock_clock = Clock(
        timestamp=mock_time.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=real_datetime(2026, 9, 14, 9, 30, 0, tzinfo=ZoneInfo("America/New_York")),
        next_close=real_datetime(2026, 9, 14, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )
    monkeypatch.setattr(broker, "clock", lambda: mock_clock)

    # Force universe.get_universe() to raise AssetFilterError
    def mock_get_universe(broker):
        raise AssetFilterError("GET /v2/assets -> HTTP 500 Internal Server Error")

    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    # Mock datetime.now() to prevent after-hours guard
    with patch('datetime.datetime') as mock_datetime:
        mock_datetime.now.return_value = mock_time.astimezone(ZoneInfo("UTC"))
        mock_datetime.side_effect = lambda *args, **kw: real_datetime(*args, **kw)

        # Run nightly
        exit_code = cli.cmd_nightly(store, broker, dry_run=False)

    # Assert: exit code is 1 (failure)
    assert exit_code == 1, "Asset filter failure must exit nonzero"

    # Check run detail
    runs = store.runs("nightly", 1)
    assert len(runs) == 1
    import json
    detail = json.loads(runs[0]["detail"])

    assert "asset_filter_failed" in detail, "Run detail must record asset_filter_failed"
    assert detail["evaluated"] == 0, "Evaluated count must be 0"
    assert any("asset_filter_failed" in r for r in detail["reasons"]), \
        "Reasons must contain asset_filter_failed"

    # Check atlas front output
    cli.cmd_front(store, broker=None)
    out = capsys.readouterr().out

    # Front should show ASSET_FILTER_FAILED or similar error state
    # The exact format depends on cmd_front implementation
    assert "HTTP 500" in out or "asset_filter" in out.lower(), \
        "atlas front must show asset filter failure"
