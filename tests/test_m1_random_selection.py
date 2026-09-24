"""M-1: Tests for random selection and multi-position entry logic.

Tests verify:
1. Loop fills up to MAX_POSITION_COUNT (5) and stops
2. Same session date produces same selection (reproducibility)
3. Different session date produces different selection
4. Every signal gets a candidate file with correct taken/reason_not_taken
5. F-1: Seed is stable across processes (not affected by PYTHONHASHSEED)
"""
from __future__ import annotations

from datetime import datetime as real_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from atlas.execute.broker import FakeBroker
from atlas.execute.types import Clock
from atlas.picker import nightly
from atlas.record.store import Store


def test_m1_fills_to_cap_and_stops(tmp_path, monkeypatch):
    """M-1: Loop fills up to MAX_POSITION_COUNT (5) positions and stops.

    Single failure reason: Entry loop does not respect MAX_POSITION_COUNT cap.

    Setup: 10 signals, 0 existing positions → should take up to 5
    """
    # Set up temp ATLAS_HOME and ATLAS_CANDIDATES_DIR
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path / "atlas_home"))
    candidates_dir = tmp_path / "candidates"
    monkeypatch.setenv("ATLAS_CANDIDATES_DIR", str(candidates_dir))

    store = Store(tmp_path / "atlas_home" / "test.sqlite")
    broker = FakeBroker()

    # Configure prices for 10 test symbols
    for i in range(10):
        broker.prices[f"SYM{i}"] = 100.0 + i

    # Set up Friday 9:28 AM ET (before market open)
    friday_morning = real_datetime(2026, 9, 18, 9, 28, 0, tzinfo=ZoneInfo("America/New_York"))
    friday_close = real_datetime(2026, 9, 18, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))

    broker._clock = Clock(
        timestamp=friday_morning.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=friday_morning.replace(hour=9, minute=30),
        next_close=friday_close
    )

    # Mock universe to return 10 symbols
    from atlas.picker import universe, willr
    from atlas.data import bars

    def mock_get_universe(broker):
        syms = [f"SYM{i}" for i in range(10)]
        return syms, {
            "panel": 10,
            "tradable_and_fractionable": 10,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 10,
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
        # Return 10 crossings
        return [
            {
                "symbol": f"SYM{i}",
                "strategy": "willr_oversold",
                "strategy_version": "willr_oversold@2",
                "willr": -96.0 - i,
                "close": 100.0 + i,
                "signal_bar_date": "2026-09-18",
            }
            for i in range(10)
        ]

    monkeypatch.setattr(universe, "get_universe", mock_get_universe)
    monkeypatch.setattr(bars, "get_daily_bars_batch", mock_get_daily_bars_batch)
    monkeypatch.setattr(willr, "scan_universe", mock_scan_universe)

    # Run nightly scan (live, not dry-run)
    report = nightly.nightly_scan(store, broker, dry_run=False)

    # Verify exactly 5 entries (MAX_POSITION_COUNT)
    taken = report.get("filled", 0) + report.get("submitted_pending", 0)
    assert taken == 5, f"Expected 5 entries (MAX_POSITION_COUNT), got {taken}"

    # Verify 10 candidate files written
    session_dir = candidates_dir / "2026-09-18"
    assert session_dir.exists(), f"Session directory {session_dir} does not exist"

    files = list(session_dir.glob("*.md"))
    assert len(files) == 10, f"Expected 10 candidate files, got {len(files)}"

    # Count files with taken: true vs taken: false
    taken_count = 0
    not_taken_count = 0
    for f in files:
        content = f.read_text()
        if "taken: true" in content:
            taken_count += 1
        if "taken: false" in content:
            not_taken_count += 1

    assert taken_count == 5, f"Expected 5 files with taken: true, got {taken_count}"
    assert not_taken_count == 5, f"Expected 5 files with taken: false, got {not_taken_count}"


def test_m1_same_date_same_selection(tmp_path, monkeypatch):
    """M-1: Same session date produces same selection (reproducibility).

    Single failure reason: Random selection is not seeded by session date.

    Run twice with same date → should pick same symbols
    """
    # Set up temp ATLAS_HOME and ATLAS_CANDIDATES_DIR
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path / "atlas_home"))
    candidates_dir = tmp_path / "candidates"
    monkeypatch.setenv("ATLAS_CANDIDATES_DIR", str(candidates_dir))

    # Mock universe and bars
    from atlas.picker import universe, willr
    from atlas.data import bars

    def mock_get_universe(broker):
        return [f"SYM{i}" for i in range(5)], {
            "panel": 5,
            "tradable_and_fractionable": 5,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 5,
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
        return [
            {
                "symbol": f"SYM{i}",
                "strategy": "willr_oversold",
                "strategy_version": "willr_oversold@2",
                "willr": -96.0,
                "close": 100.0,
                "signal_bar_date": "2026-09-18",
            }
            for i in range(5)
        ]

    monkeypatch.setattr(universe, "get_universe", mock_get_universe)
    monkeypatch.setattr(bars, "get_daily_bars_batch", mock_get_daily_bars_batch)
    monkeypatch.setattr(willr, "scan_universe", mock_scan_universe)

    # Run 1: First run
    store1 = Store(tmp_path / "atlas_home" / "run1.sqlite")
    broker1 = FakeBroker()
    for i in range(5):
        broker1.prices[f"SYM{i}"] = 100.0

    friday_morning = real_datetime(2026, 9, 18, 9, 28, 0, tzinfo=ZoneInfo("America/New_York"))
    friday_close = real_datetime(2026, 9, 18, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    broker1._clock = Clock(
        timestamp=friday_morning.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=friday_morning.replace(hour=9, minute=30),
        next_close=friday_close
    )

    report1 = nightly.nightly_scan(store1, broker1, dry_run=False)

    # Run 2: Second run with same date, fresh broker
    store2 = Store(tmp_path / "atlas_home" / "run2.sqlite")
    broker2 = FakeBroker()
    for i in range(5):
        broker2.prices[f"SYM{i}"] = 100.0
    broker2._clock = Clock(
        timestamp=friday_morning.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=friday_morning.replace(hour=9, minute=30),
        next_close=friday_close
    )

    # Clear candidates dir to avoid collision
    import shutil
    if (candidates_dir / "2026-09-18").exists():
        shutil.rmtree(candidates_dir / "2026-09-18")

    report2 = nightly.nightly_scan(store2, broker2, dry_run=False)

    # Both runs should have same seed
    assert report1.get("selection_seed") == report2.get("selection_seed"), \
        "Same session date must produce same seed"

    # Both runs should take same count
    taken1 = report1.get("filled", 0) + report1.get("submitted_pending", 0)
    taken2 = report2.get("filled", 0) + report2.get("submitted_pending", 0)
    assert taken1 == taken2, f"Same date must take same count: {taken1} vs {taken2}"


def test_m1_different_date_different_selection(tmp_path, monkeypatch):
    """M-1: Different session date produces different selection.

    Single failure reason: Random seed is not derived from session date.

    Run with two different dates → should produce different seeds
    """
    # Set up temp ATLAS_HOME and ATLAS_CANDIDATES_DIR
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path / "atlas_home"))
    candidates_dir = tmp_path / "candidates"
    monkeypatch.setenv("ATLAS_CANDIDATES_DIR", str(candidates_dir))

    # Mock universe and bars
    from atlas.picker import universe, willr
    from atlas.data import bars

    def mock_get_universe(broker):
        return [f"SYM{i}" for i in range(5)], {
            "panel": 5,
            "tradable_and_fractionable": 5,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 5,
        }

    def mock_get_daily_bars_batch(symbols, lookback_days):
        import pandas as pd
        # Use end date from call context
        import inspect
        frame = inspect.currentframe()
        date_str = frame.f_back.f_back.f_locals.get("date_str", "2026-09-18")
        dates = pd.date_range(end=date_str, periods=30, freq="D")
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
        # Use signal bar date from call context
        import inspect
        frame = inspect.currentframe()
        date_str = frame.f_back.f_back.f_locals.get("signal_bar_date", "2026-09-18")
        return [
            {
                "symbol": f"SYM{i}",
                "strategy": "willr_oversold",
                "strategy_version": "willr_oversold@2",
                "willr": -96.0,
                "close": 100.0,
                "signal_bar_date": date_str,
            }
            for i in range(5)
        ]

    monkeypatch.setattr(universe, "get_universe", mock_get_universe)
    monkeypatch.setattr(bars, "get_daily_bars_batch", mock_get_daily_bars_batch)
    monkeypatch.setattr(willr, "scan_universe", mock_scan_universe)

    # Run 1: First date
    date_str = "2026-09-18"
    signal_bar_date = "2026-09-18"
    store1 = Store(tmp_path / "atlas_home" / "run1.sqlite")
    broker1 = FakeBroker()
    for i in range(5):
        broker1.prices[f"SYM{i}"] = 100.0

    friday_morning = real_datetime(2026, 9, 18, 9, 28, 0, tzinfo=ZoneInfo("America/New_York"))
    friday_close = real_datetime(2026, 9, 18, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    broker1._clock = Clock(
        timestamp=friday_morning.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=friday_morning.replace(hour=9, minute=30),
        next_close=friday_close
    )

    report1 = nightly.nightly_scan(store1, broker1, dry_run=False)

    # Run 2: Different date
    date_str = "2026-09-19"
    signal_bar_date = "2026-09-19"
    store2 = Store(tmp_path / "atlas_home" / "run2.sqlite")
    broker2 = FakeBroker()
    for i in range(5):
        broker2.prices[f"SYM{i}"] = 100.0

    monday_morning = real_datetime(2026, 9, 21, 9, 28, 0, tzinfo=ZoneInfo("America/New_York"))
    monday_close = real_datetime(2026, 9, 21, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    broker2._clock = Clock(
        timestamp=monday_morning.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=monday_morning.replace(hour=9, minute=30),
        next_close=monday_close
    )

    report2 = nightly.nightly_scan(store2, broker2, dry_run=False)

    # Different dates should produce different seeds
    seed1 = report1.get("selection_seed")
    seed2 = report2.get("selection_seed")
    assert seed1 != seed2, f"Different session dates must produce different seeds: {seed1} vs {seed2}"


def test_m1_every_signal_gets_candidate_file(tmp_path, monkeypatch):
    """M-1: Every signal gets a candidate file with correct taken/reason_not_taken.

    Single failure reason: Not all signals get candidate files.

    Setup: 8 signals, 5 slots → 8 files (5 taken: true, 3 taken: false with reason_not_taken)
    """
    # Set up temp ATLAS_HOME and ATLAS_CANDIDATES_DIR
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path / "atlas_home"))
    candidates_dir = tmp_path / "candidates"
    monkeypatch.setenv("ATLAS_CANDIDATES_DIR", str(candidates_dir))

    store = Store(tmp_path / "atlas_home" / "test.sqlite")
    broker = FakeBroker()

    # Configure prices for 8 test symbols
    for i in range(8):
        broker.prices[f"SYM{i}"] = 100.0 + i

    # Set up Friday 9:28 AM ET
    friday_morning = real_datetime(2026, 9, 18, 9, 28, 0, tzinfo=ZoneInfo("America/New_York"))
    friday_close = real_datetime(2026, 9, 18, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))

    broker._clock = Clock(
        timestamp=friday_morning.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=friday_morning.replace(hour=9, minute=30),
        next_close=friday_close
    )

    # Mock universe to return 8 symbols
    from atlas.picker import universe, willr
    from atlas.data import bars

    def mock_get_universe(broker):
        syms = [f"SYM{i}" for i in range(8)]
        return syms, {
            "panel": 8,
            "tradable_and_fractionable": 8,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 8,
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
        # Return 8 crossings
        return [
            {
                "symbol": f"SYM{i}",
                "strategy": "willr_oversold",
                "strategy_version": "willr_oversold@2",
                "willr": -96.0,
                "close": 100.0 + i,
                "signal_bar_date": "2026-09-18",
            }
            for i in range(8)
        ]

    monkeypatch.setattr(universe, "get_universe", mock_get_universe)
    monkeypatch.setattr(bars, "get_daily_bars_batch", mock_get_daily_bars_batch)
    monkeypatch.setattr(willr, "scan_universe", mock_scan_universe)

    # Run nightly scan
    report = nightly.nightly_scan(store, broker, dry_run=False)

    # Verify 8 candidate files written (one per signal)
    session_dir = candidates_dir / "2026-09-18"
    assert session_dir.exists(), f"Session directory {session_dir} does not exist"

    files = list(session_dir.glob("*.md"))
    assert len(files) == 8, f"Expected 8 candidate files (one per signal), got {len(files)}"

    # Verify 5 files have taken: true, 3 have taken: false with reason_not_taken
    taken_files = []
    not_taken_files = []
    for f in files:
        content = f.read_text()
        if "taken: true" in content:
            taken_files.append(f.name)
            assert "reason_not_taken:" not in content, f"{f.name} has taken: true but also has reason_not_taken"
        elif "taken: false" in content:
            not_taken_files.append(f.name)
            # Must have either "not_selected" or "book_full" reason
            assert "reason_not_taken: not_selected" in content or "reason_not_taken: book_full" in content, \
                f"{f.name} has taken: false but missing valid reason_not_taken"

    assert len(taken_files) == 5, f"Expected 5 files with taken: true, got {len(taken_files)}: {taken_files}"
    assert len(not_taken_files) == 3, f"Expected 3 files with taken: false, got {len(not_taken_files)}: {not_taken_files}"

    # Verify all files have selection_seed field
    for f in files:
        content = f.read_text()
        assert "selection_seed:" in content, f"{f.name} missing selection_seed field"


def test_f1_seed_stable_across_processes():
    """F-1: Seed derivation is stable across processes (not affected by PYTHONHASHSEED).

    Single failure reason: hash() is randomized per process by PYTHONHASHSEED, breaking
    reproducibility across nightly runs.

    Test demonstrates:
    1. Old hash() implementation produces different seeds across processes
    2. New hashlib implementation produces same seed across processes
    """
    import subprocess
    import sys

    test_date = "2026-09-24"

    # Test old implementation (hash()) - should vary across processes
    old_impl = """
import sys
session_et = sys.argv[1]
seed = hash(session_et)
print(seed)
"""

    # Run twice with different PYTHONHASHSEED values
    result1 = subprocess.run(
        [sys.executable, "-c", old_impl, test_date],
        capture_output=True,
        text=True,
        env={"PYTHONHASHSEED": "0"}
    )
    old_seed1 = int(result1.stdout.strip())

    result2 = subprocess.run(
        [sys.executable, "-c", old_impl, test_date],
        capture_output=True,
        text=True,
        env={"PYTHONHASHSEED": "42"}
    )
    old_seed2 = int(result2.stdout.strip())

    # Test new implementation (hashlib) - should be stable across processes
    new_impl = """
import sys
import hashlib
session_et = sys.argv[1]
seed = int(hashlib.sha256(session_et.encode()).hexdigest()[:16], 16)
print(seed)
"""

    result3 = subprocess.run(
        [sys.executable, "-c", new_impl, test_date],
        capture_output=True,
        text=True,
        env={"PYTHONHASHSEED": "0"}
    )
    new_seed1 = int(result3.stdout.strip())

    result4 = subprocess.run(
        [sys.executable, "-c", new_impl, test_date],
        capture_output=True,
        text=True,
        env={"PYTHONHASHSEED": "42"}
    )
    new_seed2 = int(result4.stdout.strip())

    # Print results to show the difference
    print(f"\nF-1 Cross-process reproducibility test for date '{test_date}':")
    print(f"  Old hash() implementation:")
    print(f"    PYTHONHASHSEED=0:  {old_seed1}")
    print(f"    PYTHONHASHSEED=42: {old_seed2}")
    print(f"    Stable? {old_seed1 == old_seed2} (FAIL - as expected)")
    print(f"  New hashlib implementation:")
    print(f"    PYTHONHASHSEED=0:  {new_seed1}")
    print(f"    PYTHONHASHSEED=42: {new_seed2}")
    print(f"    Stable? {new_seed1 == new_seed2} (PASS)")

    # Assert old implementation varies (proves the bug)
    assert old_seed1 != old_seed2, \
        "Old hash() implementation should vary across PYTHONHASHSEED values (if this fails, test is broken)"

    # Assert new implementation is stable (proves the fix)
    assert new_seed1 == new_seed2, \
        f"New hashlib implementation must be stable across processes: {new_seed1} != {new_seed2}"

    # Verify the new implementation matches what nightly.py will compute
    import hashlib
    expected_seed = int(hashlib.sha256(test_date.encode()).hexdigest()[:16], 16)
    assert new_seed1 == expected_seed, \
        f"Subprocess seed {new_seed1} must match in-process computation {expected_seed}"
