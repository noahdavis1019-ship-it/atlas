"""P-2/P-3: Test book-full refusal accounting and scanned flag.

P-2 DEFECT: Early return at nightly.py:231-234 prevented scan when book full,
causing report["refused"]=0 and report["crossed"]=0 instead of proper accounting.

P-3 DEFECT: "Crossings: 0" didn't distinguish "scanned, found 0" from "did not scan".
Violates Rule 6: "A zero needs a denominator."

FIXES:
- P-2: Removed early return, scan now runs and reaches book_full handler at lines 385-415
- P-3: Added report["scanned"] = True flag after scan completes

These tests verify:
1. Book full → scan still runs → candidate files written with book_full reason
2. Book full → report["book_full"] counts suppressed evaluations
3. Book full → report["scanned"] = True distinguishes from paths where scan doesn't run
"""
from __future__ import annotations

from datetime import datetime as real_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from atlas.execute.broker import FakeBroker
from atlas.execute.types import Clock
from atlas.picker import nightly
from atlas.record.store import Store


def test_p2_book_full_refusal_accounting(tmp_path, monkeypatch):
    """P-2: Book full → scan runs → candidate files written with book_full reason.

    Single failure reason: Early return at nightly.py:231-234 prevents scan.

    Before P-2 fix:
    - len(positions) >= 5 → early return
    - report["refused"] = 0 (never incremented)
    - report["crossed"] = 0 (scan never runs)
    - No candidate files written

    After P-2 fix:
    - len(positions) >= 5 → scan still runs
    - Lines 385-415 handle book_full correctly
    - report["book_full"] = len(signals)
    - Candidate files written with taken: false, reason_not_taken: book_full
    - P-3: report["scanned"] = True
    """
    # Set up temp ATLAS_HOME and ATLAS_CANDIDATES_DIR
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path / "atlas_home"))
    candidates_dir = tmp_path / "candidates"
    monkeypatch.setenv("ATLAS_CANDIDATES_DIR", str(candidates_dir))

    store = Store(tmp_path / "atlas_home" / "test.sqlite")
    broker = FakeBroker()

    # Set up 5 existing positions (book full, MAX_POSITION_COUNT=5)
    # FakeBroker builds positions from fills, so add fills directly to broker._fills
    from atlas.execute.types import Fill

    session_date = real_datetime(2026, 9, 18, 9, 30, 0, tzinfo=ZoneInfo("America/New_York"))
    ts_iso = session_date.astimezone(ZoneInfo("UTC")).isoformat()

    existing_symbols = ["POS1", "POS2", "POS3", "POS4", "POS5"]
    for i, sym in enumerate(existing_symbols):
        # Add fill to broker (FakeBroker.positions() reads from self._fills)
        fill = Fill(
            activity_id=f"activity-{sym}",
            order_id=f"order-{sym}",
            symbol=sym,
            side="buy",
            qty=10.0,
            price=100.0 + i,
            filled_at=ts_iso,
            raw={}
        )
        broker._fills.append(fill)

    # Configure prices for current test symbols (not in book)
    broker.prices["AAPL"] = 150.25
    broker.prices["MSFT"] = 320.50
    broker.prices["GOOGL"] = 140.75

    # Also need prices for existing positions for position value calculation
    for i, sym in enumerate(existing_symbols):
        broker.prices[sym] = 100.0 + i

    # Set up Friday 9:28 AM ET (before market open, passes lateness guard)
    friday_morning = real_datetime(2026, 9, 18, 9, 28, 0, tzinfo=ZoneInfo("America/New_York"))
    friday_close = real_datetime(2026, 9, 18, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))

    broker._clock = Clock(
        timestamp=friday_morning.astimezone(ZoneInfo("UTC")),
        is_open=False,  # Before market open
        next_open=friday_morning.replace(hour=9, minute=30),
        next_close=friday_close
    )

    # Mock universe to return 3 new symbols (all will cross threshold)
    from atlas.picker import universe, willr
    from atlas.data import bars

    def mock_get_universe(broker):
        return ["AAPL", "MSFT", "GOOGL"], {
            "panel": 3,
            "tradable_and_fractionable": 3,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 3,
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
                "Close": [95.5] * 30,
                "Volume": [1000000] * 30,
            }, index=dates)
        return bars_dict

    def mock_scan_universe(symbols, bars_by_symbol):
        # Return 3 crossings
        return [
            {
                "symbol": "AAPL",
                "strategy": "willr_oversold",
                "strategy_version": "willr_oversold@2",
                "willr": -98.5,
                "close": 150.25,
                "signal_bar_date": "2026-09-18",
            },
            {
                "symbol": "MSFT",
                "strategy": "willr_oversold",
                "strategy_version": "willr_oversold@2",
                "willr": -97.0,
                "close": 320.50,
                "signal_bar_date": "2026-09-18",
            },
            {
                "symbol": "GOOGL",
                "strategy": "willr_oversold",
                "strategy_version": "willr_oversold@2",
                "willr": -96.0,
                "close": 140.75,
                "signal_bar_date": "2026-09-18",
            },
        ]

    monkeypatch.setattr(universe, "get_universe", mock_get_universe)
    monkeypatch.setattr(bars, "get_daily_bars_batch", mock_get_daily_bars_batch)
    monkeypatch.setattr(willr, "scan_universe", mock_scan_universe)

    # Run nightly scan (live, not dry-run)
    report = nightly.nightly_scan(store, broker, dry_run=False)

    # P-2 ASSERTIONS: Verify book_full accounting

    # Verify scan ran (P-3 fix)
    assert report.get("scanned") is True, \
        "P-3: report must have scanned=True when scan runs"

    # Verify crossings were found
    assert report.get("crossed", 0) == 3, \
        f"P-2: Scan must run and find 3 crossings even when book full, got {report.get('crossed', 0)}"

    # Verify book_full accounting
    assert report.get("book_full", 0) == 3, \
        f"P-2: All 3 signals must be counted as book_full, got {report.get('book_full', 0)}"

    # Verify no entries were submitted (book was full)
    assert report.get("submitted", 0) == 0, \
        "P-2: Book full must submit 0 entries"

    # Verify candidate files were written
    session_dir = candidates_dir / "2026-09-18"
    assert session_dir.exists(), \
        f"P-2: Session directory {session_dir} must exist even when book full"

    files = list(session_dir.glob("*.md"))
    assert len(files) == 3, \
        f"P-2: Expected 3 candidate files (book_full), got {len(files)}: {[f.name for f in files]}"

    # Verify all files have taken: false and reason_not_taken: book_full
    for symbol in ["AAPL", "MSFT", "GOOGL"]:
        file_path = session_dir / f"{symbol}-2026-09-18.md"
        assert file_path.exists(), f"P-2: {symbol} candidate file missing"
        content = file_path.read_text()
        assert "taken: false" in content, \
            f"P-2: {symbol} file must have taken: false (book was full)"
        assert "reason_not_taken: book_full" in content, \
            f"P-2: {symbol} file must have reason_not_taken: book_full"


def test_p3_scanned_flag_distinguishes_scan_paths(tmp_path, monkeypatch):
    """P-3: report["scanned"] distinguishes "scanned, found 0" from "did not scan".

    Single failure reason: Zero crossings without denominator violates Rule 6.

    Rule 6 (CLAUDE.md:36): "A zero needs a denominator, and different facts need
    different counters."

    Before P-3 fix:
    - "Crossings: 0" could mean:
      1. Scanned universe, found 0 oversold signals
      2. Did not scan (early return, universe incomplete, etc.)
    - No way to distinguish these facts

    After P-3 fix:
    - report["scanned"] = True set after scan completes (nightly.py:358)
    - "Crossings: 0, scanned: True" = evaluated universe, found none
    - "Crossings: 0, scanned: absent" = scan did not run

    This test verifies scanned flag is set when scan runs successfully.
    The book_full test above also verifies scanned=True on that path.
    """
    # Set up temp ATLAS_HOME and ATLAS_CANDIDATES_DIR
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path / "atlas_home"))
    candidates_dir = tmp_path / "candidates"
    monkeypatch.setenv("ATLAS_CANDIDATES_DIR", str(candidates_dir))

    store = Store(tmp_path / "atlas_home" / "test.sqlite")
    broker = FakeBroker()

    # No existing positions, book is empty

    # Configure prices (not used since no crossings)
    broker.prices["AAPL"] = 150.25

    # Set up Friday 9:28 AM ET
    friday_morning = real_datetime(2026, 9, 18, 9, 28, 0, tzinfo=ZoneInfo("America/New_York"))
    friday_close = real_datetime(2026, 9, 18, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))

    broker._clock = Clock(
        timestamp=friday_morning.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=friday_morning.replace(hour=9, minute=30),
        next_close=friday_close
    )

    # Mock universe and scan to return 0 crossings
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
            # Bars that DON'T trigger willr < -95 (close near high, not low)
            bars_dict[sym] = pd.DataFrame({
                "Open": [100.0] * 30,
                "High": [105.0] * 30,
                "Low": [95.0] * 30,
                "Close": [104.5] * 30,  # Close near high → willr near 0
                "Volume": [1000000] * 30,
            }, index=dates)
        return bars_dict

    def mock_scan_universe(symbols, bars_by_symbol):
        # Return ZERO crossings (not oversold enough)
        return []

    monkeypatch.setattr(universe, "get_universe", mock_get_universe)
    monkeypatch.setattr(bars, "get_daily_bars_batch", mock_get_daily_bars_batch)
    monkeypatch.setattr(willr, "scan_universe", mock_scan_universe)

    # Run nightly scan
    report = nightly.nightly_scan(store, broker, dry_run=False)

    # P-3 ASSERTIONS: Verify scanned flag set when scan runs

    assert report.get("scanned") is True, \
        "P-3: report must have scanned=True even when 0 crossings found"

    assert report.get("crossed", 0) == 0, \
        "P-3: No crossings expected (willr not oversold enough)"

    assert report.get("evaluated", 0) == 1, \
        "P-3: 1 symbol evaluated (AAPL)"

    # With scanned=True and crossed=0, we know definitively:
    # "Scanned 1 symbol, found 0 oversold"
    # NOT "Did not scan" or "Scan aborted early"

    # This satisfies Rule 6: the zero has a denominator (scanned: true)
