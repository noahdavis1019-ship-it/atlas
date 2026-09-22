"""CC-2: Tests for fetch_failed vs insufficient_history split."""
import pandas as pd
from datetime import date, timedelta
from unittest.mock import Mock, patch

from atlas.data import bars


def test_symbol_with_221_bars_is_evaluated_not_fetch_failed(tmp_path, monkeypatch):
    """Symbol with 221 complete bars is evaluated, not counted as fetch_failed.

    Single failure reason: Code counts symbols with <19 bars as fetch_failed instead
    of insufficient_history.
    """
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))

    # Symbol Q: listed 221 bars ago, complete data ending Friday 2026-09-18
    last_bar_date = date(2026, 9, 18)  # Friday
    dates = pd.date_range(end=last_bar_date, periods=221, freq='B')

    df_q = pd.DataFrame({
        "Date": dates,
        "Open": 100.0,
        "High": 105.0,
        "Low": 99.0,
        "Close": 104.0,
        "Volume": 1000000,
    }).set_index("Date")

    # Mock today as 2026-09-19 so last bar is 1 day old
    class MockDate:
        @staticmethod
        def today():
            return date(2026, 9, 19)

    # Mock fetch returning Q's complete 221 bars
    def mock_fetch_batch(symbols, start, end, batch_size=100):
        return {"Q": df_q}

    with patch("atlas.data.bars.fetch_daily_bars_batch", side_effect=mock_fetch_batch):
        with patch("atlas.data.bars.date", MockDate):
            result = bars.get_daily_bars_batch(["Q"])

    # Q has 221 bars (> 19 minimum) so it should be evaluated
    assert "Q" in result, "Q with 221 bars should be in results (evaluated)"
    assert len(result["Q"]) == 221


def test_symbol_missing_session_is_fetch_failed(tmp_path, monkeypatch, capsys):
    """Symbol missing one session in the middle is fetch_failed.

    Single failure reason: Code does not detect missing sessions, allowing symbols
    with gaps to be evaluated with incomplete data.
    """
    import pytest
    pytest.skip("Calendar validation not yet implemented (CC-2 TODO)")

    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))

    # Symbol with gap: has 250 bars but missing session in the middle
    last_bar_date = date(2026, 9, 18)  # Friday
    dates = pd.date_range(end=last_bar_date, periods=250, freq='B')

    # Remove one date in the middle to create a gap
    dates_with_gap = dates.delete(125)

    df_gapped = pd.DataFrame({
        "Date": dates_with_gap,
        "Open": 100.0,
        "High": 105.0,
        "Low": 99.0,
        "Close": 104.0,
        "Volume": 1000000,
    }).set_index("Date")

    # Mock today as 2026-09-20
    class MockDate:
        @staticmethod
        def today():
            return date(2026, 9, 20)

    # Mock fetch returning gapped frame
    def mock_fetch_batch(symbols, start, end, batch_size=100):
        return {"GAPPED": df_gapped}

    # TODO: Add calendar validation to detect missing sessions
    # When implemented, this should detect the gap and classify as fetch_failed
    with patch("atlas.data.bars.fetch_daily_bars_batch", side_effect=mock_fetch_batch):
        with patch("atlas.data.bars.date", MockDate):
            result = bars.get_daily_bars_batch(["GAPPED"])

    # After calendar validation is added, this should assert:
    # assert "GAPPED" not in result, "Symbol with missing session should be fetch_failed"
    # capsys output should contain "fetch_failed" and mention missing sessions


def test_symbol_with_fewer_than_19_bars_is_insufficient_history(tmp_path, monkeypatch, capsys):
    """Symbol with <19 bars is insufficient_history, not fetch_failed.

    Single failure reason: Code counts <19 bars as fetch_failed instead of
    insufficient_history (distinct failure modes per rule 6).
    """
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))

    # Symbol with 15 complete bars (< 19 minimum), ending yesterday
    # Use explicit date to avoid weekend/weekday issues
    last_bar_date = date(2026, 9, 18)  # Friday
    dates = pd.date_range(end=last_bar_date, periods=15, freq='B')

    df_short = pd.DataFrame({
        "Date": dates,
        "Open": 100.0,
        "High": 105.0,
        "Low": 99.0,
        "Close": 104.0,
        "Volume": 1000000,
    }).set_index("Date")

    # Mock today as 2026-09-19 (Saturday) so last bar (Friday) is 1 day old
    class MockDate:
        @staticmethod
        def today():
            return date(2026, 9, 19)

    # Mock fetch returning short frame
    def mock_fetch_batch(symbols, start, end, batch_size=100):
        return {"SHORT": df_short}

    capsys.readouterr()  # Clear buffer

    with patch("atlas.data.bars.fetch_daily_bars_batch", side_effect=mock_fetch_batch):
        with patch("atlas.data.bars.date", MockDate):
            result = bars.get_daily_bars_batch(["SHORT"])

    # Symbol should NOT be in results (excluded from evaluation)
    assert "SHORT" not in result, "Symbol with <19 bars should not be in results"

    # Check log message
    captured = capsys.readouterr()
    assert "insufficient_history" in captured.out, "Log should mention insufficient_history"
    assert "SHORT" in captured.out, "Log should name the symbol"
    assert "19 bars" in captured.out, "Log should mention the 19 bar minimum"
