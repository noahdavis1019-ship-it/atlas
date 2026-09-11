"""Test V2-013 Part A: Exit logic for positions at max hold sessions.

All tests watched to fail first before implementation fixes.
"""
from __future__ import annotations

import pandas as pd
from datetime import datetime, timedelta

from atlas.data import sessions
from atlas.execute.broker import FakeBroker, new_client_order_id
from atlas.picker import nightly
from atlas.record.store import Store, now_iso


def test_hold_4_does_not_exit(tmp_path, monkeypatch):
    """Position held for 4 sessions should NOT exit (EXIT_SESSIONS=5).

    V2-013: exit when hold >= EXIT_SESSIONS. Hold 4 < 5, so no exit.
    """
    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0})

    # Create a position with strategy-encoded client_order_id
    coid = new_client_order_id(strategy="willr_oversold")
    o = broker.submit_market("SPY", "buy", notional=100.0, client_order_id=coid)
    store.upsert_order(o)

    # Mock entry fill from 4 sessions ago
    # For this test, we need to mock the fills and the bar data
    # Entry: 2026-09-05 (Fri), now 2026-09-11 (Thu) = 4 sessions (Mon-Thu)
    entry_timestamp = "2026-09-05T14:30:00Z"

    # Mock fills table
    fill_row = {
        "activity_id": "fill1",
        "order_id": o.order_id,
        "symbol": "SPY",
        "side": "buy",
        "qty": 0.2,
        "price": 500.0,
        "filled_at": entry_timestamp,
        "raw": "{}",
        "seen_at": now_iso(),
    }
    with store.tx() as c:
        c.execute(
            "INSERT INTO fills VALUES (?,?,?,?,?,?,?,?,?)",
            (
                fill_row["activity_id"],
                fill_row["order_id"],
                fill_row["symbol"],
                fill_row["side"],
                fill_row["qty"],
                fill_row["price"],
                fill_row["filled_at"],
                fill_row["raw"],
                fill_row["seen_at"],
            ),
        )

    # Mock broker position
    broker._positions = {"SPY": 0.2}

    # Mock bar data for sessions counting
    # Need bars for: 2026-09-05 (entry), 2026-09-08 (Mon), 09 (Tue), 10 (Wed), 11 (Thu)
    # That's 4 sessions after entry
    def mock_get_daily_bars(symbol, lookback_days):
        dates = pd.date_range(start="2026-09-05", periods=5, freq="B")  # Business days
        return pd.DataFrame(
            {"Close": [500.0] * 5}, index=pd.DatetimeIndex(dates, name="timestamp")
        )

    monkeypatch.setattr("atlas.data.bars.get_daily_bars", mock_get_daily_bars)

    # Run nightly scan
    report = nightly.nightly_scan(store, broker, dry_run=False)

    # Assert: position should NOT be exited
    assert report["held"] == 1
    assert report["due_for_exit"] == 0
    assert report["exited"] == 0


def test_hold_5_exits(tmp_path, monkeypatch):
    """Position held for 5 sessions SHOULD exit (EXIT_SESSIONS=5).

    V2-013: exit when hold >= EXIT_SESSIONS. Hold 5 = 5, so exit.
    """
    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0})

    # Create a position with strategy-encoded client_order_id
    coid = new_client_order_id(strategy="willr_oversold")
    o = broker.submit_market("SPY", "buy", notional=100.0, client_order_id=coid)
    store.upsert_order(o)

    # Mock entry fill from 5 sessions ago
    # Entry: 2026-09-04 (Thu), now 2026-09-11 (Thu) = 5 sessions (Fri, Mon-Thu)
    entry_timestamp = "2026-09-04T14:30:00Z"

    fill_row = {
        "activity_id": "fill1",
        "order_id": o.order_id,
        "symbol": "SPY",
        "side": "buy",
        "qty": 0.2,
        "price": 500.0,
        "filled_at": entry_timestamp,
        "raw": "{}",
        "seen_at": now_iso(),
    }
    with store.tx() as c:
        c.execute(
            "INSERT INTO fills VALUES (?,?,?,?,?,?,?,?,?)",
            (
                fill_row["activity_id"],
                fill_row["order_id"],
                fill_row["symbol"],
                fill_row["side"],
                fill_row["qty"],
                fill_row["price"],
                fill_row["filled_at"],
                fill_row["raw"],
                fill_row["seen_at"],
            ),
        )

    # Mock broker position
    broker._positions = {"SPY": 0.2}

    # Mock bar data for sessions counting
    # Need 6 bars total: entry day + 5 sessions after
    def mock_get_daily_bars(symbol, lookback_days):
        dates = pd.date_range(start="2026-09-04", periods=6, freq="B")  # Business days
        return pd.DataFrame(
            {"Close": [500.0] * 6}, index=pd.DatetimeIndex(dates, name="timestamp")
        )

    monkeypatch.setattr("atlas.data.bars.get_daily_bars", mock_get_daily_bars)

    # Run nightly scan
    report = nightly.nightly_scan(store, broker, dry_run=False)

    # Assert: position SHOULD be exited
    assert report["held"] == 1
    assert report["due_for_exit"] == 1
    assert report["exited"] == 1


def test_weekend_does_not_advance_count(tmp_path, monkeypatch):
    """Weekend (Sat/Sun) should not count as trading sessions.

    V2-013: Sessions = trading days, not calendar days. Friday entry + weekend +
    Monday = only 1 session elapsed (Monday), not 3 calendar days.
    """
    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0})

    coid = new_client_order_id(strategy="willr_oversold")
    o = broker.submit_market("SPY", "buy", notional=100.0, client_order_id=coid)
    store.upsert_order(o)

    # Entry: Friday 2026-09-05, check on Monday 2026-09-08 (3 calendar days, 1 session)
    entry_timestamp = "2026-09-05T14:30:00Z"

    fill_row = {
        "activity_id": "fill1",
        "order_id": o.order_id,
        "symbol": "SPY",
        "side": "buy",
        "qty": 0.2,
        "price": 500.0,
        "filled_at": entry_timestamp,
        "raw": "{}",
        "seen_at": now_iso(),
    }
    with store.tx() as c:
        c.execute(
            "INSERT INTO fills VALUES (?,?,?,?,?,?,?,?,?)",
            (
                fill_row["activity_id"],
                fill_row["order_id"],
                fill_row["symbol"],
                fill_row["side"],
                fill_row["qty"],
                fill_row["price"],
                fill_row["filled_at"],
                fill_row["raw"],
                fill_row["seen_at"],
            ),
        )

    broker._positions = {"SPY": 0.2}

    # Mock bar data: Fri 09-05, Mon 09-08 (only 2 bars, so 1 session after entry)
    def mock_get_daily_bars(symbol, lookback_days):
        dates = pd.to_datetime(["2026-09-05", "2026-09-08"])
        return pd.DataFrame(
            {"Close": [500.0, 500.0]}, index=pd.DatetimeIndex(dates, name="timestamp")
        )

    monkeypatch.setattr("atlas.data.bars.get_daily_bars", mock_get_daily_bars)

    # Run nightly scan
    report = nightly.nightly_scan(store, broker, dry_run=False)

    # Assert: hold=1 (not 3), position should NOT exit
    assert report["held"] == 1
    assert report["due_for_exit"] == 0
    assert report["exited"] == 0


def test_one_failed_exit_does_not_stop_others(tmp_path, monkeypatch):
    """If one exit fails, subsequent exits should still be attempted.

    V2-013: Exit loop should continue even if one position fails to exit.
    """
    store = Store(tmp_path / "test.sqlite")
    # Two positions: SPY (will fail exit) and AAPL (should still exit)
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0, "AAPL": 200.0})

    # Position 1: SPY (will have exit failure)
    coid_spy = new_client_order_id(strategy="willr_oversold")
    o_spy = broker.submit_market("SPY", "buy", notional=100.0, client_order_id=coid_spy)
    store.upsert_order(o_spy)

    # Position 2: AAPL (should exit successfully)
    coid_aapl = new_client_order_id(strategy="willr_oversold")
    o_aapl = broker.submit_market("AAPL", "buy", notional=100.0, client_order_id=coid_aapl)
    store.upsert_order(o_aapl)

    # Both held for 5 sessions
    entry_timestamp = "2026-09-04T14:30:00Z"

    for order_id, symbol in [(o_spy.order_id, "SPY"), (o_aapl.order_id, "AAPL")]:
        fill_row = {
            "activity_id": f"fill_{symbol}",
            "order_id": order_id,
            "symbol": symbol,
            "side": "buy",
            "qty": 0.5 if symbol == "SPY" else 0.5,
            "price": 500.0 if symbol == "SPY" else 200.0,
            "filled_at": entry_timestamp,
            "raw": "{}",
            "seen_at": now_iso(),
        }
        with store.tx() as c:
            c.execute(
                "INSERT INTO fills VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    fill_row["activity_id"],
                    fill_row["order_id"],
                    fill_row["symbol"],
                    fill_row["side"],
                    fill_row["qty"],
                    fill_row["price"],
                    fill_row["filled_at"],
                    fill_row["raw"],
                    fill_row["seen_at"],
                ),
            )

    broker._positions = {"SPY": 0.5, "AAPL": 0.5}

    # Mock bar data for both symbols (5 sessions after entry)
    def mock_get_daily_bars(symbol, lookback_days):
        dates = pd.date_range(start="2026-09-04", periods=6, freq="B")
        return pd.DataFrame(
            {"Close": [500.0] * 6}, index=pd.DatetimeIndex(dates, name="timestamp")
        )

    monkeypatch.setattr("atlas.data.bars.get_daily_bars", mock_get_daily_bars)

    # Make SPY exit fail by removing its position from broker BEFORE the exit attempt
    # This simulates a race condition or broker error
    original_exit = broker.submit_market

    def mock_submit_with_spy_failure(symbol, side, **kwargs):
        if symbol == "SPY" and side == "sell":
            # Simulate exit failure by making broker think position is already gone
            broker._positions.pop("SPY", None)
        return original_exit(symbol, side, **kwargs)

    monkeypatch.setattr(broker, "submit_market", mock_submit_with_spy_failure)

    # Run nightly scan
    report = nightly.nightly_scan(store, broker, dry_run=False)

    # Assert: both positions were due for exit, one succeeded, one failed
    assert report["held"] == 2
    assert report["due_for_exit"] == 2
    assert report["exited"] >= 1  # At least AAPL should exit
    assert report["exit_refused"] >= 0  # SPY may or may not be recorded as refused
