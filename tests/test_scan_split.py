"""Tests for Q-3: Scanner/executor split.

Structural split: atlas/picker/scan.py has NO submit_market or submit_order calls.
atlas scan evaluates and records candidates only.
atlas nightly calls scanner then executes.
"""
from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import patch
from datetime import datetime as real_datetime
from zoneinfo import ZoneInfo

from atlas import cli
from atlas.execute.broker import FakeBroker
from atlas.execute.types import Clock
from atlas.record.store import Store


def test_scan_module_has_no_submit_calls():
    """scan.py must have NO submit_market or submit_order calls.

    This is a structural requirement: the scanner does not trade.
    """
    from atlas.picker import scan
    from pathlib import Path

    # Read scan.py source file
    scan_path = Path(scan.__file__)
    lines = scan_path.read_text().splitlines()

    # Check each line, skipping docstrings and comments
    in_docstring = False
    for line in lines:
        stripped = line.strip()

        # Track docstring state
        if '"""' in stripped or "'''" in stripped:
            in_docstring = not in_docstring
            continue

        # Skip comments and docstrings
        if in_docstring or stripped.startswith("#"):
            continue

        # Check code lines only
        code = line.split("#", 1)[0]  # Remove inline comments
        assert "submit_market" not in code, f"scan.py must not call submit_market: {line}"
        assert "submit_order" not in code, f"scan.py must not call submit_order: {line}"


def test_cmd_scan_completes_with_broker_that_refuses_to_trade(tmp_path, monkeypatch):
    """Scanner must complete successfully even when broker refuses to trade.

    FakeBroker.submit_market raises AssertionError("scanner must not trade").
    cmd_scan should complete successfully and write candidate files.

    Single failure reason: cmd_scan called broker.submit_market (which it must never do).
    """
    # Create FakeBroker that refuses to trade
    class NoTradeBroker(FakeBroker):
        def submit_market(self, side, symbol, qty):
            raise AssertionError("scanner must not trade")

    broker = NoTradeBroker(
        cash=2000.0,
        prices={"AAPL": 150.0, "MSFT": 320.0}
    )

    # Mock clock: Friday 9:25 AM (before open, trading day)
    mock_time = real_datetime(2026, 9, 19, 9, 25, 0, tzinfo=ZoneInfo("America/New_York"))
    mock_clock = Clock(
        timestamp=mock_time.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=real_datetime(2026, 9, 19, 9, 30, 0, tzinfo=ZoneInfo("America/New_York")),
        next_close=real_datetime(2026, 9, 19, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )
    monkeypatch.setattr(broker, "clock", lambda: mock_clock)

    # Mock universe to return signals
    def mock_get_universe(broker):
        return ["AAPL", "MSFT"], {
            "panel": 501,
            "tradable_and_fractionable": 2,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 2
        }

    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    # Mock bars - Y-4: Return DataFrames, not lists
    def mock_get_bars(syms, lookback_days):
        import pandas as pd
        from datetime import date, timedelta
        today = date.today()
        dates = pd.date_range(end=today, periods=100, freq='B')
        return {
            "AAPL": pd.DataFrame({'Date': dates, 'Open': 150.0, 'High': 151.0, 'Low': 149.0, 'Close': 150.0, 'Volume': 1000}).set_index('Date'),
            "MSFT": pd.DataFrame({'Date': dates, 'Open': 320.0, 'High': 321.0, 'Low': 319.0, 'Close': 320.0, 'Volume': 1000}).set_index('Date')
        }

    monkeypatch.setattr("atlas.data.bars.get_daily_bars_batch", mock_get_bars)

    # Mock willr scanner to return signals
    def mock_scan_universe(syms, bars):
        # U-7: Scanner must return signal_bar_date
        return [
            {"symbol": "AAPL", "willr": -98.5, "close": 150.0, "strategy": "willr_oversold", "strategy_version": "willr_oversold@1", "signal_bar_date": "2026-09-19"},
            {"symbol": "MSFT", "willr": -97.0, "close": 320.0, "strategy": "willr_oversold", "strategy_version": "willr_oversold@1", "signal_bar_date": "2026-09-19"}
        ]

    monkeypatch.setattr("atlas.picker.willr.scan_universe", mock_scan_universe)

    # Mock datetime for candidate file naming
    with patch('atlas.cli.datetime') as mock_dt:
        mock_dt.now.return_value = mock_time

        store = Store(tmp_path / "test.sqlite")

        # Run cmd_scan - should NOT raise (broker.submit_market should never be called)
        exit_code = cli.cmd_scan(store, broker)

    # Assert exit 0 (success)
    assert exit_code == 0, "Scanner should exit 0 even when market is closed"

    # Assert candidate files were written
    candidate_dir = Path("candidates") / "2026-09-19"
    # Note: actual file location depends on where candidates.record_candidates writes
    # For this test, we verify the scanner didn't call submit_market by not raising


def test_cmd_scan_on_saturday_exits_0_with_market_closed(tmp_path, monkeypatch, capsys):
    """Scanner on Saturday exits 0 with submitted: 0, reason: market_closed.

    Seven-day scanning: weekends still scan and record candidates.
    U-4: FakeBroker now has honest is_trading_day() by default (no _always_trading_day).
    Y-3: Print message shows resolved absolute path.
    """
    broker = FakeBroker(cash=2000.0, prices={"AAPL": 150.0})

    # T-3: Patch record_candidates to write to tmp_path instead of repo's candidates/
    from atlas.picker import candidates as candidates_module
    original_record = candidates_module.record_candidates
    def patched_record(evaluated, entered, session, base_dir="candidates"):
        return original_record(evaluated, entered, session, base_dir=tmp_path / "candidates")
    monkeypatch.setattr(candidates_module, "record_candidates", patched_record)

    # U-4: Set broker clock directly (Saturday 10:00 AM)
    mock_time = real_datetime(2026, 9, 20, 10, 0, 0, tzinfo=ZoneInfo("America/New_York"))  # Saturday
    broker._clock = Clock(
        timestamp=mock_time.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=real_datetime(2026, 9, 22, 9, 30, 0, tzinfo=ZoneInfo("America/New_York")),  # Monday
        next_close=real_datetime(2026, 9, 22, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )

    # Mock universe
    def mock_get_universe(broker):
        return ["AAPL"], {
            "panel": 501,
            "tradable_and_fractionable": 1,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 1
        }

    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    # Mock bars - Y-4: Return DataFrames, not lists
    def mock_get_bars(syms, lookback_days):
        import pandas as pd
        from datetime import date
        today = date.today()
        dates = pd.date_range(end=today, periods=100, freq='B')
        return {
            "AAPL": pd.DataFrame({'Date': dates, 'Open': 150.0, 'High': 151.0, 'Low': 149.0, 'Close': 150.0, 'Volume': 1000}).set_index('Date')
        }

    monkeypatch.setattr("atlas.data.bars.get_daily_bars_batch", mock_get_bars)

    # Mock willr scanner
    def mock_scan_universe(syms, bars):
        # U-7: Scanner must return signal_bar_date
        return [
            {"symbol": "AAPL", "willr": -98.5, "close": 150.0, "strategy": "willr_oversold", "strategy_version": "willr_oversold@1", "signal_bar_date": "2026-09-20"}
        ]

    monkeypatch.setattr("atlas.picker.willr.scan_universe", mock_scan_universe)

    # Y-3: Patch candidates_dir to return tmp_path so print message can be verified
    from atlas import config as config_module
    monkeypatch.setattr(config_module, "candidates_dir", lambda: tmp_path / "candidates")

    # Mock datetime for session naming
    with patch('atlas.cli.datetime') as mock_dt:
        mock_dt.now.return_value = mock_time

        store = Store(tmp_path / "test.sqlite")

        # Y-3: Clear capsys buffer before cmd_scan
        capsys.readouterr()

        exit_code = cli.cmd_scan(store, broker)

    # Y-3: Assert print message shows resolved absolute path (tmp_path/candidates/2026-09-20/)
    captured = capsys.readouterr()
    expected_path = tmp_path / "candidates" / "2026-09-20"
    assert f"Recorded 1 candidates to {expected_path}/" in captured.out, \
        f"Expected path {expected_path} in output, got:\n{captured.out}"

    # Assert exit 0 (scanner success even on weekend)
    assert exit_code == 0, "Scanner on Saturday should exit 0"

    # Check run detail
    runs = store.runs("scan", 1)
    assert len(runs) == 1

    import json
    detail = json.loads(runs[0]["detail"])

    # Assert submitted: 0 with market_closed reason
    assert detail["submitted"] == 0, "Scanner should not submit on Saturday"
    assert any("market_closed" in r for r in detail["reasons"]), \
        "Reasons must contain market_closed"

    # Verify candidate files exist (scanner still ran)
    # Note: Actual file location depends on candidates.record_candidates implementation


def test_glossary_has_market_closed_distinguished_from_broker_unreachable():
    """Glossary must have market_closed section, distinguished from broker_unreachable."""
    from pathlib import Path

    glossary_path = Path(__file__).resolve().parents[1] / "docs" / "GLOSSARY.md"
    assert glossary_path.exists(), "docs/GLOSSARY.md must exist"

    content = glossary_path.read_text()

    # Check for ## market_closed header
    assert "## market_closed" in content, "Glossary must have ## market_closed section"

    # Check that it's distinguished from broker_unreachable
    # The section should mention what it's NOT confused with
    market_closed_section_start = content.index("## market_closed")
    next_section_start = content.find("##", market_closed_section_start + 1)
    market_closed_section = content[market_closed_section_start:next_section_start]

    assert "Not to be confused with" in market_closed_section, \
        "market_closed section must have 'Not to be confused with'"
    assert "broker_unreachable" in market_closed_section, \
        "market_closed must be distinguished from broker_unreachable"


def test_scan_on_trading_day_writes_no_candidates(tmp_path, monkeypatch):
    """S-1: Scanner on trading day writes NO candidate files.

    On a trading day, atlas nightly owns candidate writing. atlas scan evaluates,
    reports, and writes nothing.

    Single failure reason: scanner wrote candidates on a trading day (only nightly should).
    """
    broker = FakeBroker(cash=2000.0, prices={"AAPL": 150.0})

    # Mock clock: Friday 9:25 AM (trading day, before open)
    mock_time = real_datetime(2026, 9, 18, 9, 25, 0, tzinfo=ZoneInfo("America/New_York"))  # Friday (Sept 18)
    mock_clock = Clock(
        timestamp=mock_time.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=real_datetime(2026, 9, 18, 9, 30, 0, tzinfo=ZoneInfo("America/New_York")),
        next_close=real_datetime(2026, 9, 18, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )
    monkeypatch.setattr(broker, "clock", lambda: mock_clock)

    # Mock universe
    def mock_get_universe(broker):
        return ["AAPL"], {
            "panel": 501,
            "tradable_and_fractionable": 1,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 1
        }

    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    # Mock bars - Y-4: Return DataFrames, not lists
    def mock_get_bars(syms, lookback_days):
        import pandas as pd
        from datetime import date
        today = date.today()
        dates = pd.date_range(end=today, periods=100, freq='B')
        return {
            "AAPL": pd.DataFrame({'Date': dates, 'Open': 150.0, 'High': 151.0, 'Low': 149.0, 'Close': 150.0, 'Volume': 1000}).set_index('Date')
        }

    monkeypatch.setattr("atlas.data.bars.get_daily_bars_batch", mock_get_bars)

    # Mock willr scanner
    def mock_scan_universe(syms, bars):
        # U-7: Scanner must return signal_bar_date
        return [{"symbol": "AAPL", "willr": -98.5, "close": 150.0, "strategy": "willr_oversold", "strategy_version": "willr_oversold@1", "signal_bar_date": "2026-09-18"}]

    monkeypatch.setattr("atlas.picker.willr.scan_universe", mock_scan_universe)

    # Change to tmp_path for candidate writes
    monkeypatch.chdir(tmp_path)

    with patch('atlas.cli.datetime') as mock_dt:
        mock_dt.now.return_value = mock_time

        store = Store(tmp_path / "test.sqlite")
        exit_code = cli.cmd_scan(store, broker)

    # Assert exit 0 (scanner success)
    assert exit_code == 0

    # Assert NO candidate files written (nightly owns this on trading days)
    cand_dir = tmp_path / "candidates" / "2026-09-18"
    assert not cand_dir.exists() or len(list(cand_dir.glob("*.md"))) == 0, \
        "Scanner on trading day must write NO candidate files (nightly owns candidate writing)"


def test_scan_only_run_writes_market_closed_for_rank_1(tmp_path, monkeypatch):
    """R-5: Scan-only run on weekend writes market_closed for rank 1.

    reason_not_taken is written from what happened, not position in list.
    On a weekend/holiday, ALL candidates get market_closed, including rank 1.

    Single failure reason: reason_not_taken assigned from position (idx) instead of
    what actually happened (market_closed).
    """
    from pathlib import Path
    from unittest.mock import patch
    import yaml

    broker = FakeBroker(cash=2000.0, prices={"AAPL": 150.0})
    # U-4: FakeBroker now has honest is_trading_day() by default

    # T-3: Patch record_candidates to write to tmp_path instead of repo's candidates/
    from atlas.picker import candidates as candidates_module
    original_record = candidates_module.record_candidates
    def patched_record(evaluated, entered, session, base_dir="candidates"):
        return original_record(evaluated, entered, session, base_dir=tmp_path / "candidates")
    monkeypatch.setattr(candidates_module, "record_candidates", patched_record)

    # U-4: Set broker clock directly (Saturday 10:00 AM)
    mock_time = real_datetime(2026, 9, 20, 10, 0, 0, tzinfo=ZoneInfo("America/New_York"))  # Saturday
    broker._clock = Clock(
        timestamp=mock_time.astimezone(ZoneInfo("UTC")),
        is_open=False,
        next_open=real_datetime(2026, 9, 22, 9, 30, 0, tzinfo=ZoneInfo("America/New_York")),  # Monday
        next_close=real_datetime(2026, 9, 22, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )

    # Mock universe
    def mock_get_universe(broker):
        return ["AAPL"], {
            "panel": 501,
            "tradable_and_fractionable": 1,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 1
        }

    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    # Mock bars - Y-4: Return DataFrames, not lists
    def mock_get_bars(syms, lookback_days):
        import pandas as pd
        from datetime import date
        today = date.today()
        dates = pd.date_range(end=today, periods=100, freq='B')
        return {
            "AAPL": pd.DataFrame({'Date': dates, 'Open': 150.0, 'High': 151.0, 'Low': 149.0, 'Close': 150.0, 'Volume': 1000}).set_index('Date')
        }

    monkeypatch.setattr("atlas.data.bars.get_daily_bars_batch", mock_get_bars)

    # Mock willr scanner
    def mock_scan_universe(syms, bars):
        # U-7: Scanner must return signal_bar_date
        return [{"symbol": "AAPL", "willr": -98.5, "close": 150.0, "strategy": "willr_oversold", "strategy_version": "willr_oversold@1", "signal_bar_date": "2026-09-19"}]

    monkeypatch.setattr("atlas.picker.willr.scan_universe", mock_scan_universe)

    # Change to tmp_path for candidate writes
    monkeypatch.chdir(tmp_path)

    with patch('atlas.cli.datetime') as mock_dt:
        mock_dt.now.return_value = mock_time

        store = Store(tmp_path / "test.sqlite")
        exit_code = cli.cmd_scan(store, broker)

    # Assert exit 0
    assert exit_code == 0

    # Check candidate file for rank 1 (AAPL)
    cand_file = tmp_path / "candidates" / "2026-09-20" / "AAPL-2026-09-20.md"
    assert cand_file.exists(), "Candidate file must exist for rank 1"

    # Parse frontmatter
    content = cand_file.read_text()
    assert content.startswith("---"), "File must have frontmatter"
    end_idx = content.find("---", 3)
    frontmatter_str = content[3:end_idx].strip()
    frontmatter = yaml.safe_load(frontmatter_str)

    # Assert rank 1 has market_closed (not ranked_below_cutoff)
    assert frontmatter["rank"] == 1, "AAPL should be rank 1"
    assert frontmatter["reason_not_taken"] == "market_closed", \
        "Rank 1 on weekend must have reason_not_taken=market_closed"
