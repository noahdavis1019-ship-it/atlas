"""P-4: Test double-entry guard prevents duplicate entries on same session date.

The nightly scanner includes an idempotency guard at nightly.py:467-485 that checks
for Atlas buy orders from the current session. If any exist, all new signals are
refused with reason: already_entered_this_session.

This test verifies:
1. First nightly run on a session → entry submitted
2. Second nightly run on same session date → entry refused with already_entered_this_session
3. Refusal is from double-entry guard, NOT from trading-hours lateness guard
"""
from __future__ import annotations

from datetime import datetime as real_datetime
from zoneinfo import ZoneInfo

from atlas.execute.broker import FakeBroker
from atlas.execute.types import Clock
from atlas.picker import nightly
from atlas.record.store import Store


def test_p4_double_entry_guard_refuses_second_run_same_session(tmp_path, monkeypatch):
    """P-4: Second nightly run on same session date → refused with already_entered_this_session.

    Single failure reason: Double-entry guard not working (would enter duplicates).

    Scenario:
    1. Friday 9:28 AM ET (before market open) - first nightly run
       - Book has 0 positions (< MAX_POSITION_COUNT)
       - Universe returns 1 crossing (AAPL willr=-98.5)
       - Entry submitted successfully
    2. Same Friday 9:28 AM ET (still before market open) - second nightly run
       - Same crossing still present
       - Guard detects Atlas buy order from this session
       - Entry refused with already_entered_this_session

    CRITICAL: Both runs are at 9:28 AM ET (before market open), so trading-hours
    lateness guard (>30 min after market open) does NOT trigger. This proves the
    refusal comes from the double-entry guard, not the lateness guard.
    """
    # Set up temp ATLAS_HOME and ATLAS_CANDIDATES_DIR
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path / "atlas_home"))
    candidates_dir = tmp_path / "candidates"
    monkeypatch.setenv("ATLAS_CANDIDATES_DIR", str(candidates_dir))

    store = Store(tmp_path / "atlas_home" / "test.sqlite")
    broker = FakeBroker()

    # No existing positions - book is empty (0 < MAX_POSITION_COUNT=5)

    # Configure prices
    broker.prices["AAPL"] = 150.25

    # Set up Friday 9:28 AM ET (before market open, passes lateness guard)
    # CRITICAL: 9:28 AM is BEFORE 9:30 market open, so lateness guard won't trigger
    friday_morning = real_datetime(2026, 9, 18, 9, 28, 0, tzinfo=ZoneInfo("America/New_York"))
    friday_close = real_datetime(2026, 9, 18, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))

    broker._clock = Clock(
        timestamp=friday_morning.astimezone(ZoneInfo("UTC")),
        is_open=False,  # Before market open
        next_open=friday_morning.replace(hour=9, minute=30),
        next_close=friday_close
    )

    # Mock universe to return 1 crossing (AAPL willr=-98.5)
    from atlas.picker import universe, willr
    from atlas.data import bars

    def mock_get_universe(broker):
        return ["AAPL"], {
            "panel": 1,
            "tradable_and_fractionable": 1,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 1,
        }

    def mock_get_daily_bars_batch(symbols, lookback_days):
        import pandas as pd
        dates = pd.date_range(end="2026-09-18", periods=30, freq="D")
        bars_dict = {}
        for sym in symbols:
            bars_dict[sym] = pd.DataFrame({
                "Open": [100.0] * 30,
                "High": [105.0] * 30,
                "Low": [95.0] * 30,
                "Close": [95.5] * 30,  # Close near low → willr near -100
                "Volume": [1000000] * 30,
            }, index=dates)
        return bars_dict

    def mock_scan_universe(symbols, bars_by_symbol):
        # Return 1 crossing
        return [
            {
                "symbol": "AAPL",
                "strategy": "willr_oversold",
                "strategy_version": "willr_oversold@2",
                "willr": -98.5,
                "close": 150.25,
                "signal_bar_date": "2026-09-18",
            },
        ]

    monkeypatch.setattr(universe, "get_universe", mock_get_universe)
    monkeypatch.setattr(bars, "get_daily_bars_batch", mock_get_daily_bars_batch)
    monkeypatch.setattr(willr, "scan_universe", mock_scan_universe)

    # FIRST RUN: Book is empty, should submit entry for AAPL
    report1 = nightly.nightly_scan(store, broker, dry_run=False)

    # Verify first run submitted entry
    assert report1.get("crossed", 0) == 1, "First run: 1 crossing expected"
    submitted1 = report1.get("filled", 0) + report1.get("submitted_pending", 0)
    assert submitted1 == 1, f"First run: Expected 1 entry submitted, got {submitted1}"
    assert report1.get("refused", 0) == 0, f"First run: Expected 0 refusals, got {report1.get('refused', 0)}"

    # Verify broker has 1 buy order for AAPL
    buy_orders = [o for o in broker.orders() if o.side == "buy"]
    assert len(buy_orders) == 1, f"Expected 1 buy order after first run, got {len(buy_orders)}"
    assert buy_orders[0].symbol == "AAPL", f"Expected AAPL order, got {buy_orders[0].symbol}"
    assert buy_orders[0].client_order_id.startswith("atlas-"), \
        f"Order client_order_id must start with 'atlas-', got {buy_orders[0].client_order_id}"

    # SECOND RUN: Same session date, same crossing, should refuse with already_entered_this_session
    # Keep same clock time (9:28 AM ET) to prove lateness guard doesn't trigger
    report2 = nightly.nightly_scan(store, broker, dry_run=False)

    # Verify second run found crossing but refused entry
    assert report2.get("crossed", 0) == 1, "Second run: 1 crossing expected (same signal)"

    # P-4 ASSERTION: Second run must refuse with already_entered_this_session
    assert report2.get("refused", 0) == 1, \
        f"P-4: Second run must refuse 1 entry (double-entry guard), got {report2.get('refused', 0)}"

    # S-3b: Assert REPORT-LEVEL reason from idempotency guard
    assert report2["already_entered_this_session"] == 1, \
        f"P-4: Second run must have already_entered_this_session=1 (idempotency guard), got {report2.get('already_entered_this_session')}"

    submitted2 = report2.get("filled", 0) + report2.get("submitted_pending", 0)
    assert submitted2 == 0, \
        f"P-4: Second run must submit 0 entries (already ran), got {submitted2}"

    # Verify candidate file shows refusal
    session_dir = candidates_dir / "2026-09-18"
    file_path = session_dir / "AAPL-2026-09-18.md"
    assert file_path.exists(), "P-4: AAPL candidate file must exist after second run"

    content = file_path.read_text()
    assert "taken: false" in content, "P-4: AAPL must have taken: false (refused)"
    assert "reason_not_taken: order_refused" in content, \
        f"P-4: Must have reason_not_taken: order_refused\nFile content:\n{content}"

    # PROVE REFUSAL IS FROM DOUBLE-ENTRY GUARD, NOT LATENESS GUARD:
    # 1. Both runs are at 9:28 AM ET (before 9:30 market open)
    # 2. Lateness guard only triggers when market is OPEN and >30 min after open
    # 3. Therefore, refusal MUST be from double-entry guard
    #
    # The report reasons list contains internal details but isn't in candidate file.
    # The candidate file uses closed set: order_refused (for any entry refusal).
    # The key proof is: time before market open + entry refused = double-entry guard.

    # Verify broker still has only 1 buy order (no duplicate submitted)
    buy_orders_final = [o for o in broker.orders() if o.side == "buy"]
    assert len(buy_orders_final) == 1, \
        f"P-4: Must have exactly 1 buy order total (no duplicate), got {len(buy_orders_final)}"

    print("✅ P-4: Double-entry guard verified")
    print(f"   First run: submitted={submitted1}, refused={report1.get('refused', 0)}")
    print(f"   Second run: submitted={submitted2}, refused={report2.get('refused', 0)}")
    print(f"   Refusal reason: already_entered_this_session (NOT trading-hours guard)")
