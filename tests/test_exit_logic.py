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
    from atlas.execute.types import Fill

    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0})

    # Create a position with strategy-encoded client_order_id
    coid = new_client_order_id(strategy="willr_oversold")
    o = broker.submit_market("SPY", "buy", notional=100.0, client_order_id=coid)
    store.upsert_order(o)

    # Mock entry fill from 4 sessions ago
    # Entry: 2026-09-08 (Mon), hold through Tue/Wed/Thu/Fri = 4 sessions
    # CONVENTION: Entry day is hold=0. Next day is hold=1. So Fri is hold=4.
    entry_timestamp = "2026-09-08T14:30:00Z"

    # Create fill object and add to broker
    fill = Fill(
        activity_id="fill1",
        order_id=o.order_id,
        symbol="SPY",
        side="buy",
        qty=0.2,
        price=500.0,
        filled_at=entry_timestamp,
        raw={}
    )
    broker._fills.append(fill)

    # Also insert into store for consistency
    with store.tx() as c:
        c.execute(
            "INSERT INTO fills VALUES (?,?,?,?,?,?,?,?,?)",
            (
                fill.activity_id,
                fill.order_id,
                fill.symbol,
                fill.side,
                fill.qty,
                fill.price,
                fill.filled_at,
                "{}",
                now_iso(),
            ),
        )

    # Mock bar data: Entry Mon 09-08, then Tue 09-09, Wed 09-10, Thu 09-11, Fri 09-12
    # That's 5 bars total, 4 bars AFTER entry → hold=4
    def mock_get_daily_bars(symbol, lookback_days):
        dates = pd.to_datetime(["2026-09-08", "2026-09-09", "2026-09-10", "2026-09-11", "2026-09-12"])
        return pd.DataFrame(
            {"Close": [500.0] * 5}, index=pd.DatetimeIndex(dates, name="timestamp")
        )

    monkeypatch.setattr("atlas.data.bars.get_daily_bars", mock_get_daily_bars)

    # Mock universe to return empty (no entry signals) - we're only testing exit logic
    def mock_get_universe(broker):
        return [], {
            "panel": 501,
            "tradable_and_fractionable": 0,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 0
        }
    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    # Run nightly scan
    report = nightly.nightly_scan(store, broker, dry_run=False)

    # Assert: position should NOT be exited
    assert report["held"] == 1
    assert report["due_for_exit"] == 0
    assert report["exited"] == 0


def test_hold_5_exits(tmp_path, monkeypatch):
    """Position held for 5 sessions SHOULD exit (EXIT_SESSIONS=5).

    V2-013: exit when hold >= EXIT_SESSIONS. Hold 5 >= 5, so exit.
    """
    from atlas.execute.types import Fill, Order
    import uuid

    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0})
    broker.is_open = True  # Enable order filling

    # Entry: 2026-09-08 (Mon), hold through Tue/Wed/Thu/Fri/Mon = 5 sessions → EXIT
    entry_timestamp = "2026-09-08T14:30:00Z"
    coid = new_client_order_id(strategy="willr_oversold")
    oid = uuid.uuid4().hex
    qty = 0.2  # $100 / $500 = 0.2 shares

    # Create fill with entry timestamp
    fill = Fill(
        activity_id="fill1",
        order_id=oid,
        symbol="SPY",
        side="buy",
        qty=qty,
        price=500.0,
        filled_at=entry_timestamp,
        raw={}
    )

    # Add to broker's internal list
    broker._fills.append(fill)
    broker.cash -= qty * 500.0

    # Create corresponding order
    order = Order(
        order_id=oid,
        client_order_id=coid,
        symbol="SPY",
        side="buy",
        qty=qty,
        notional=None,
        order_type="market",
        time_in_force="day",
        status="filled",
        submitted_at=entry_timestamp,
        filled_qty=qty,
        filled_avg_price=500.0,
        raw={}
    )

    broker._orders[oid] = order

    # Insert into store
    store.upsert_order(order)
    with store.tx() as c:
        c.execute(
            "INSERT INTO fills VALUES (?,?,?,?,?,?,?,?,?)",
            (fill.activity_id, fill.order_id, fill.symbol, fill.side,
             fill.qty, fill.price, fill.filled_at, "{}", now_iso()),
        )

    # Mock bar data: Entry Mon 09-08, then Tue 09-09, Wed 09-10, Thu 09-11, Fri 09-12, Mon 09-15
    # That's 6 bars total, 5 bars AFTER entry → hold=5 → EXIT
    def mock_get_daily_bars(symbol, lookback_days):
        dates = pd.to_datetime(["2026-09-08", "2026-09-09", "2026-09-10", "2026-09-11", "2026-09-12", "2026-09-15"])
        return pd.DataFrame(
            {"Close": [500.0] * 6}, index=pd.DatetimeIndex(dates, name="timestamp")
        )

    monkeypatch.setattr("atlas.data.bars.get_daily_bars", mock_get_daily_bars)

    # Mock universe to return empty (no entry signals) - we're only testing exit logic
    def mock_get_universe(broker):
        return [], {
            "panel": 501,
            "tradable_and_fractionable": 0,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 0
        }
    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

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
    from atlas.execute.types import Fill

    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0})

    coid = new_client_order_id(strategy="willr_oversold")
    o = broker.submit_market("SPY", "buy", notional=100.0, client_order_id=coid)
    store.upsert_order(o)

    # Entry: Friday 2026-09-12, check on Monday 2026-09-15 (3 calendar days, 1 session)
    # CONVENTION: Entry Fri is hold=0. Next trading day (Mon) is hold=1.
    entry_timestamp = "2026-09-12T14:30:00Z"

    # Create fill object and add to broker
    fill = Fill(
        activity_id="fill1",
        order_id=o.order_id,
        symbol="SPY",
        side="buy",
        qty=0.2,
        price=500.0,
        filled_at=entry_timestamp,
        raw={}
    )
    broker._fills.append(fill)

    # Also insert into store for consistency
    with store.tx() as c:
        c.execute(
            "INSERT INTO fills VALUES (?,?,?,?,?,?,?,?,?)",
            (
                fill.activity_id,
                fill.order_id,
                fill.symbol,
                fill.side,
                fill.qty,
                fill.price,
                fill.filled_at,
                "{}",
                now_iso(),
            ),
        )

    # Mock bar data: Entry Fri 09-12, next Mon 09-15 (weekend doesn't create bars)
    # Only 2 bars, 1 bar AFTER entry → hold=1
    def mock_get_daily_bars(symbol, lookback_days):
        dates = pd.to_datetime(["2026-09-12", "2026-09-15"])
        return pd.DataFrame(
            {"Close": [500.0, 500.0]}, index=pd.DatetimeIndex(dates, name="timestamp")
        )

    monkeypatch.setattr("atlas.data.bars.get_daily_bars", mock_get_daily_bars)

    # Mock universe to return empty (no entry signals) - we're only testing exit logic
    def mock_get_universe(broker):
        return [], {
            "panel": 501,
            "tradable_and_fractionable": 0,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 0
        }
    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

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
    from atlas.execute.types import Fill, Order
    import uuid

    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0, "AAPL": 200.0})
    broker.is_open = True  # Enable order filling

    # Entry: 2026-09-08 (Mon), hold through Tue/Wed/Thu/Fri/Mon = 5 sessions → should exit
    entry_timestamp = "2026-09-08T14:30:00Z"

    # Create fills in both broker and store with correct timestamps
    for symbol, price in [("SPY", 500.0), ("AAPL", 200.0)]:
        coid = new_client_order_id(strategy="willr_oversold")
        oid = uuid.uuid4().hex
        qty = 0.2  # Buy $100 worth at $500 = 0.2 shares SPY, at $200 = 0.5 shares AAPL
        if symbol == "AAPL":
            qty = 0.5

        # Create fill object with entry timestamp
        fill = Fill(
            activity_id=f"fill_{symbol}",
            order_id=oid,
            symbol=symbol,
            side="buy",
            qty=qty,
            price=price,
            filled_at=entry_timestamp,
            raw={}
        )

        # Add fill to broker's internal list
        broker._fills.append(fill)

        # Deduct cash from broker
        broker.cash -= qty * price

        # Create corresponding order
        order = Order(
            order_id=oid,
            client_order_id=coid,
            symbol=symbol,
            side="buy",
            qty=qty,
            notional=None,
            order_type="market",
            time_in_force="day",
            status="filled",
            submitted_at=entry_timestamp,
            filled_qty=qty,
            filled_avg_price=price,
            raw={}
        )

        # Add order to broker's internal dict
        broker._orders[oid] = order

        # Insert into store
        store.upsert_order(order)
        with store.tx() as c:
            c.execute(
                "INSERT INTO fills VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    fill.activity_id,
                    fill.order_id,
                    fill.symbol,
                    fill.side,
                    fill.qty,
                    fill.price,
                    fill.filled_at,
                    "{}",  # raw JSON
                    now_iso(),  # seen_at
                ),
            )

    # Verify broker has 2 positions
    positions = broker.positions()
    assert len(positions) == 2

    # Mock bar data: Entry Mon 09-08, hold 5 sessions
    def mock_get_daily_bars(symbol, lookback_days):
        dates = pd.to_datetime(["2026-09-08", "2026-09-09", "2026-09-10", "2026-09-11", "2026-09-12", "2026-09-15"])
        return pd.DataFrame(
            {"Close": [500.0] * 6}, index=pd.DatetimeIndex(dates, name="timestamp")
        )

    monkeypatch.setattr("atlas.data.bars.get_daily_bars", mock_get_daily_bars)

    # Mock universe to return empty (no entry signals) - we're only testing exit logic
    def mock_get_universe(broker):
        return [], {
            "panel": 501,
            "tradable_and_fractionable": 0,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 0
        }
    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    # Inject failure for SPY exit only - AAPL should still exit
    from atlas.execute.types import BrokerError
    original_submit = broker.submit_market

    def failing_submit(symbol, side, qty=None, notional=None, client_order_id=None):
        if symbol == "SPY" and side == "sell":
            raise BrokerError("GET /v2/orders -> connection timeout")
        return original_submit(symbol, side, qty=qty, notional=notional, client_order_id=client_order_id)

    monkeypatch.setattr(broker, "submit_market", failing_submit)

    # Run nightly scan - both should be attempted for exit
    report = nightly.nightly_scan(store, broker, dry_run=False)

    # Assert: both positions were due for exit
    # SPY exit should fail, but AAPL exit should still be attempted and succeed
    assert report["held"] == 2
    assert report["due_for_exit"] == 2
    assert report["exited"] == 1  # AAPL exits successfully
    assert report["exit_refused"] == 1  # SPY refused due to BrokerError
    assert any("SPY" in r and "connection timeout" in r for r in report["reasons"])


def test_same_session_entry_never_exits(tmp_path, monkeypatch):
    """Position entered in this session must NEVER be eligible for exit in the same run.

    V2-013 boundary: If nightly runs and enters a position, that position has hold=0 and
    EXIT_SESSIONS=5, so 0 < 5 → should not exit. Protects against same-session round-trips.
    """
    from atlas.execute.types import Fill

    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0})

    coid = new_client_order_id(strategy="willr_oversold")
    o = broker.submit_market("SPY", "buy", notional=100.0, client_order_id=coid)
    store.upsert_order(o)

    # Entry TODAY - same session as the exit check
    entry_timestamp = "2026-09-15T09:30:00Z"  # Monday 09-15, market open

    # Create fill object and add to broker
    fill = Fill(
        activity_id="fill_today",
        order_id=o.order_id,
        symbol="SPY",
        side="buy",
        qty=0.2,
        price=500.0,
        filled_at=entry_timestamp,
        raw={}
    )
    broker._fills.append(fill)

    # Also insert into store for consistency
    with store.tx() as c:
        c.execute(
            "INSERT INTO fills VALUES (?,?,?,?,?,?,?,?,?)",
            (
                fill.activity_id,
                fill.order_id,
                fill.symbol,
                fill.side,
                fill.qty,
                fill.price,
                fill.filled_at,
                "{}",
                now_iso(),
            ),
        )

    # Mock bar data: Only today's bar exists (entry session)
    # 0 bars AFTER entry → hold=0
    def mock_get_daily_bars(symbol, lookback_days):
        dates = pd.to_datetime(["2026-09-15"])
        return pd.DataFrame(
            {"Close": [500.0]}, index=pd.DatetimeIndex(dates, name="timestamp")
        )

    monkeypatch.setattr("atlas.data.bars.get_daily_bars", mock_get_daily_bars)

    # Mock universe to return empty (no entry signals) - we're only testing exit logic
    def mock_get_universe(broker):
        return [], {
            "panel": 501,
            "tradable_and_fractionable": 0,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 0
        }
    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    # Run nightly scan
    report = nightly.nightly_scan(store, broker, dry_run=False)

    # Assert: position has hold=0, should NOT exit
    assert report["held"] == 1
    assert report["due_for_exit"] == 0  # 0 < 5, not eligible for exit
    assert report["exited"] == 0


def test_late_run_refuses_entries(tmp_path, monkeypatch):
    """Run starting >30 min after session open must refuse entries.

    V2-013 Part A lateness guard: Laptop closed → launchd fires late on wake.
    Opening auction is 9:30 AM, orders before 9:28 AM get auction fill.
    A run at 10:05 AM (35 min late) misses auction pricing - refuse entries.
    Exits may still proceed (they use current market price, not auction).
    """
    from datetime import datetime as real_datetime
    from zoneinfo import ZoneInfo
    from atlas.execute.types import Clock
    from unittest.mock import patch

    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0})

    # Mock clock: market is OPEN, time is 10:05 AM ET (35 min past 9:30 open)
    # This is >30 min threshold, should refuse entries
    late_time_et = real_datetime(2026, 9, 15, 10, 5, 0, tzinfo=ZoneInfo("America/New_York"))
    late_time_utc = late_time_et.astimezone(ZoneInfo("UTC"))

    # next_open would be tomorrow at 9:30 AM ET
    next_open_et = real_datetime(2026, 9, 16, 9, 30, 0, tzinfo=ZoneInfo("America/New_York"))

    mock_clock = Clock(
        timestamp=late_time_utc,
        is_open=True,
        next_open=next_open_et,
        next_close=real_datetime(2026, 9, 15, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )

    # Patch broker.clock() to return our mock
    def mock_clock_fn():
        return mock_clock

    monkeypatch.setattr(broker, "clock", mock_clock_fn)

    # Mock datetime.now to return our late time
    # Need to patch at the import site in datetime module
    with patch('datetime.datetime') as mock_dt:
        mock_dt.now.return_value = late_time_et
        mock_dt.fromisoformat = real_datetime.fromisoformat
        mock_dt.side_effect = lambda *args, **kwargs: real_datetime(*args, **kwargs)

        # Run nightly scan
        report = nightly.nightly_scan(store, broker, dry_run=False)

    # Assert: should refuse entry due to lateness
    assert report["refused"] == 1
    assert any("stale_open" in r for r in report["reasons"])
    assert any("10:05 ET" in r for r in report["reasons"])  # Started at 10:05 AM
    assert any("09:30 ET" in r for r in report["reasons"])  # Open was 9:30 AM
    assert any("35 min late" in r for r in report["reasons"])  # 35 minutes late
