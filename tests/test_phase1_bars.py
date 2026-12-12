"""Tests for atlas/data/bars.py (Phase 1 data layer).

Rule 4: No test touches a production path. These tests use mocked HTTP responses.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import pandas as pd
import pytest

from atlas.data import bars


def test_cache_dir_created(tmp_path: Path, monkeypatch):
    """Cache directory is created under ATLAS_HOME."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    d = bars._cache_dir()
    assert d == tmp_path / "bars"
    assert d.exists()


def test_cache_path(tmp_path: Path, monkeypatch):
    """Cache file path is $ATLAS_HOME/bars/{SYMBOL}.csv."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    p = bars._cache_path("AAPL")
    assert p == tmp_path / "bars" / "AAPL.csv"


def test_save_and_load_cache(tmp_path: Path, monkeypatch):
    """Bars round-trip through cache."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))

    # Create sample data
    df = pd.DataFrame({
        "Date": pd.to_datetime(["2026-09-01", "2026-09-02", "2026-09-03"]),
        "Open": [100.0, 101.0, 102.0],
        "High": [105.0, 106.0, 107.0],
        "Low": [99.0, 100.0, 101.0],
        "Close": [104.0, 105.0, 106.0],
        "Volume": [1000000, 1100000, 1200000],
    }).set_index("Date")

    # Save
    bars.save_bars_to_cache("TEST", df)

    # Load
    loaded = bars.load_cached_bars("TEST")
    assert loaded is not None
    assert len(loaded) == 3
    assert list(loaded.columns) == ["Open", "High", "Low", "Close", "Volume"]
    assert loaded.loc["2026-09-01", "Close"] == 104.0


def test_load_missing_cache_returns_none(tmp_path: Path, monkeypatch):
    """load_cached_bars returns None if file doesn't exist."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    result = bars.load_cached_bars("MISSING")
    assert result is None


@patch("atlas.data.bars.requests.get")
def test_fetch_daily_bars_success(mock_get, tmp_path: Path, monkeypatch):
    """fetch_daily_bars parses Alpaca API response correctly."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    monkeypatch.setenv("ALPACA_API_KEY_ID", "test_key")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "test_secret")

    # Mock response
    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "bars": [
            {"t": "2026-09-01T00:00:00Z", "o": 100.0, "h": 105.0, "l": 99.0, "c": 104.0, "v": 1000000},
            {"t": "2026-09-02T00:00:00Z", "o": 104.0, "h": 108.0, "l": 103.0, "c": 107.0, "v": 1100000},
        ]
    }
    mock_get.return_value = mock_response

    df = bars.fetch_daily_bars("AAPL", date(2026, 9, 1), date(2026, 9, 2))

    assert len(df) == 2
    assert list(df.columns) == ["Open", "High", "Low", "Close", "Volume"]
    assert df.loc["2026-09-01", "Close"] == 104.0
    assert df.loc["2026-09-02", "Close"] == 107.0


@patch("atlas.data.bars.requests.get")
def test_fetch_daily_bars_empty_response(mock_get, tmp_path: Path, monkeypatch):
    """fetch_daily_bars handles empty bars list."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    monkeypatch.setenv("ALPACA_API_KEY_ID", "test_key")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "test_secret")

    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"bars": []}
    mock_get.return_value = mock_response

    df = bars.fetch_daily_bars("MISSING", date(2026, 9, 1), date(2026, 9, 2))
    assert df.empty
    assert df.index.name == "Date"
    assert list(df.columns) == ["Open", "High", "Low", "Close", "Volume"]


@patch("atlas.data.bars.requests.get")
def test_fetch_daily_bars_api_error(mock_get, tmp_path: Path, monkeypatch):
    """fetch_daily_bars raises on API error."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    monkeypatch.setenv("ALPACA_API_KEY_ID", "test_key")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "test_secret")

    mock_response = Mock()
    mock_response.status_code = 401
    mock_response.text = "Unauthorized"
    mock_get.return_value = mock_response

    with pytest.raises(RuntimeError, match="401"):
        bars.fetch_daily_bars("AAPL", date(2026, 9, 1), date(2026, 9, 2))


def test_clear_cache(tmp_path: Path, monkeypatch):
    """clear_cache removes cache files."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))

    # Create some cache files
    df = pd.DataFrame({"Date": [date(2026, 9, 1)], "Close": [100.0]}).set_index("Date")
    bars.save_bars_to_cache("AAPL", df)
    bars.save_bars_to_cache("SPY", df)

    # Clear all
    count = bars.clear_cache()
    assert count == 2
    assert bars.load_cached_bars("AAPL") is None
    assert bars.load_cached_bars("SPY") is None

    # Create one more
    bars.save_bars_to_cache("MSFT", df)

    # Clear specific
    count = bars.clear_cache("MSFT")
    assert count == 1
    assert bars.load_cached_bars("MSFT") is None


@patch("atlas.data.bars.fetch_daily_bars")
def test_get_daily_bars_uses_fresh_cache(mock_fetch, tmp_path: Path, monkeypatch, frozen_today):
    """get_daily_bars uses cache if latest bar is recent."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))

    # Create cache with today's data and sufficient lookback for 365-day default
    # Y-2: Cache must have approximately 365 days of bars to pass validation
    today = frozen_today
    dates = pd.date_range(end=today, periods=251, freq='B')  # ~365 calendar days of business days
    df = pd.DataFrame({
        "Date": dates,
        "Open": 100.0,
        "High": 105.0,
        "Low": 99.0,
        "Close": 104.0,
        "Volume": 1000000,
    }).set_index("Date")
    bars.save_bars_to_cache("AAPL", df)

    # get_daily_bars should use cache, not fetch
    result = bars.get_daily_bars("AAPL")
    assert len(result) == 251
    mock_fetch.assert_not_called()


@patch("atlas.data.bars.fetch_daily_bars")
def test_get_daily_bars_fetches_if_stale(mock_fetch, tmp_path: Path, monkeypatch):
    """get_daily_bars fetches fresh data if cache is stale."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))

    # Create cache with old data (3 days ago)
    today = date.today()
    old_date = today - timedelta(days=3)
    df_old = pd.DataFrame({
        "Date": pd.to_datetime([old_date]),
        "Close": [100.0],
    }).set_index("Date")
    df_old["Open"] = df_old["High"] = df_old["Low"] = df_old["Close"]
    df_old["Volume"] = 1000000
    bars.save_bars_to_cache("AAPL", df_old)

    # Mock fetch to return fresh data
    df_fresh = pd.DataFrame({
        "Date": pd.to_datetime([today]),
        "Close": [105.0],
    }).set_index("Date")
    df_fresh["Open"] = df_fresh["High"] = df_fresh["Low"] = df_fresh["Close"]
    df_fresh["Volume"] = 1100000
    mock_fetch.return_value = df_fresh

    # get_daily_bars should fetch
    result = bars.get_daily_bars("AAPL")
    assert len(result) == 1
    assert result.loc[str(today), "Close"] == 105.0
    mock_fetch.assert_called_once()
