"""Test V2-017: Nightly reconciles on every run and drift surfaces on atlas front.

Rule 1: every run reconciles against Alpaca positions, orders and cash, and reports drift.
Drift on a scheduled run surfaces on atlas front like a crashed run does, not as a silent log line.
"""
from __future__ import annotations

from datetime import datetime as real_datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch

from atlas.cli import cmd_nightly, cmd_front
from atlas.execute.broker import FakeBroker
from atlas.execute.types import Clock
from atlas.record.store import Store


def test_nightly_reconciles_on_market_closed_skip(tmp_path, monkeypatch):
    """Weekend run that skips due to market_closed should still reconcile.

    V2-017: Every run reconciles, including market_closed skip path.
    A weekend run that reconciles is how you'd learn about a fill you didn't make.
    """
    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker()

    # Mock clock: market closed, weekend (next open >24h away)
    # Time is 9:00 AM ET Saturday (before 9:30 cutoff to avoid after-hours guard)
    saturday_morning = real_datetime(2026, 9, 13, 9, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    monday_open = real_datetime(2026, 9, 15, 9, 30, 0, tzinfo=ZoneInfo("America/New_York"))

    mock_clock = Clock(
        timestamp=saturday_morning.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=monday_open,
        next_close=real_datetime(2026, 9, 12, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )

    monkeypatch.setattr(broker, "clock", lambda: mock_clock)

    # Mock datetime.now to return Saturday morning
    with patch('datetime.datetime') as mock_dt:
        mock_dt.now.return_value = saturday_morning
        mock_dt.fromisoformat = real_datetime.fromisoformat
        mock_dt.side_effect = lambda *args, **kwargs: real_datetime(*args, **kwargs)

        # Run nightly - should skip but still reconcile
        exit_code = cmd_nightly(store, broker, dry_run=False)

    # Should succeed (no drift)
    assert exit_code == 0

    # Check that run was recorded with drift=0
    runs = store.runs("nightly", limit=1)
    assert len(runs) == 1

    import json
    detail = json.loads(runs[0]["detail"])

    # Market closed skip should have evaluated=0
    assert detail["evaluated"] == 0
    assert "market_closed" in detail["reasons"][0]

    # But should still have drift=0 (reconcile was called)
    assert detail["drift"] == 0


def test_nightly_detects_drift_and_surfaces_on_front(tmp_path, capsys, monkeypatch):
    """Drift detected during nightly should surface on atlas front.

    V2-017: Seed a drift condition, run nightly, assert drift appears in:
    1. Run record detail JSON
    2. atlas front output (like CRASHED does)
    """
    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"TSLA": 100.0})

    # Mock clock: market closed, weekend (next open >24h away)
    # Time is 9:00 AM ET Saturday (before 9:30 cutoff)
    saturday_morning = real_datetime(2026, 9, 13, 9, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    monday_open = real_datetime(2026, 9, 15, 9, 30, 0, tzinfo=ZoneInfo("America/New_York"))

    mock_clock = Clock(
        timestamp=saturday_morning.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=monday_open,
        next_close=real_datetime(2026, 9, 12, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )

    monkeypatch.setattr(broker, "clock", lambda: mock_clock)

    # Seed drift: broker has a position we don't know about (use inject_external_fill)
    broker.inject_external_fill("TSLA", "buy", 10.0, 100.0)

    # Mock datetime.now to return Saturday morning
    with patch('datetime.datetime') as mock_dt:
        mock_dt.now.return_value = saturday_morning
        mock_dt.fromisoformat = real_datetime.fromisoformat
        mock_dt.side_effect = lambda *args, **kwargs: real_datetime(*args, **kwargs)

        # Run nightly
        exit_code = cmd_nightly(store, broker, dry_run=False)

    # Should fail due to drift
    assert exit_code == 1

    # Check run record has drift detail
    runs = store.runs("nightly", limit=1)
    assert len(runs) == 1

    import json
    detail = json.loads(runs[0]["detail"])

    # Drift should be recorded (inject_external_fill creates 2 drift items: position + order)
    assert detail["drift"] >= 1
    assert "drift_detail" in detail
    assert len(detail["drift_detail"]) >= 1

    # Drift detail should identify position_missing_locally
    position_drifts = [d for d in detail["drift_detail"] if d["kind"] == "position_missing_locally"]
    assert len(position_drifts) == 1
    assert position_drifts[0]["symbol"] == "TSLA"
    assert position_drifts[0]["broker"] == 10.0

    # Now check atlas front surfaces the drift
    capsys.readouterr()  # Clear previous output
    cmd_front(store, broker)
    captured = capsys.readouterr()

    # Front should show DRIFT= like it shows CRASHED (count may be 1 or 2 depending on drift items)
    assert "DRIFT=" in captured.out
    assert "last nightly:" in captured.out


def test_nightly_reconciles_on_dry_run(tmp_path, monkeypatch):
    """Dry-run nightly should still reconcile.

    V2-017: Even dry runs reconcile to detect drift.
    """
    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"AAPL": 100.0})

    # Mock clock: market closed, weekend (next open >24h away)
    saturday_morning = real_datetime(2026, 9, 13, 9, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    monday_open = real_datetime(2026, 9, 15, 9, 30, 0, tzinfo=ZoneInfo("America/New_York"))

    mock_clock = Clock(
        timestamp=saturday_morning.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=monday_open,
        next_close=real_datetime(2026, 9, 12, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )

    monkeypatch.setattr(broker, "clock", lambda: mock_clock)

    # Seed drift (use inject_external_fill)
    broker.inject_external_fill("AAPL", "buy", 5.0, 100.0)

    # Mock datetime.now to return Saturday morning
    with patch('datetime.datetime') as mock_dt:
        mock_dt.now.return_value = saturday_morning
        mock_dt.fromisoformat = real_datetime.fromisoformat
        mock_dt.side_effect = lambda *args, **kwargs: real_datetime(*args, **kwargs)

        # Run nightly with dry_run=True
        exit_code = cmd_nightly(store, broker, dry_run=True)

    # Should fail due to drift (even on dry run)
    assert exit_code == 1

    # Check drift was recorded
    runs = store.runs("nightly", limit=1)
    assert len(runs) == 1

    import json
    detail = json.loads(runs[0]["detail"])
    assert detail["drift"] >= 1  # inject_external_fill creates position + order drift


def test_nightly_cash_drift_surfaces(tmp_path, monkeypatch):
    """Cash drift should be detected and surfaced.

    V2-017: Broker cash doesn't match derived cash → drift.
    """
    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0)

    # Take a snapshot first so reconcile has a baseline
    from atlas.record import reconcile
    reconcile.snapshot(store, broker)

    # Mock clock: market closed, weekend (next open >24h away)
    saturday_morning = real_datetime(2026, 9, 13, 9, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    monday_open = real_datetime(2026, 9, 15, 9, 30, 0, tzinfo=ZoneInfo("America/New_York"))

    mock_clock = Clock(
        timestamp=saturday_morning.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=monday_open,
        next_close=real_datetime(2026, 9, 12, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )

    monkeypatch.setattr(broker, "clock", lambda: mock_clock)

    # Seed cash drift: change broker cash without a fill to explain it
    broker.cash = 1500.0  # Lost $500 somehow

    # Mock datetime.now to return Saturday morning
    with patch('datetime.datetime') as mock_dt:
        mock_dt.now.return_value = saturday_morning
        mock_dt.fromisoformat = real_datetime.fromisoformat
        mock_dt.side_effect = lambda *args, **kwargs: real_datetime(*args, **kwargs)

        # Run nightly
        exit_code = cmd_nightly(store, broker, dry_run=False)

    # Should fail due to cash drift
    assert exit_code == 1

    # Check drift was recorded
    runs = store.runs("nightly", limit=1)
    assert len(runs) == 1

    import json
    detail = json.loads(runs[0]["detail"])
    assert detail["drift"] >= 1

    # One of the drift items should be cash
    has_cash_drift = any(
        d["kind"] == "cash" for d in detail.get("drift_detail", [])
    )
    assert has_cash_drift
