"""Y-2: Test cache validation rejects stale short caches when lookback increases.

When lookback_days changes (e.g., 365→400 in V-1), cache must reject old caches
that don't have enough bars, even if their latest bar is recent.

This test will FAIL before the fix and PASS after.
"""
from __future__ import annotations

import pytest
from datetime import date, timedelta
from pathlib import Path
import pandas as pd

from atlas.data import bars


def test_cache_rejects_short_lookback_when_longer_requested(tmp_path, monkeypatch):
    """Cache with 251 bars (365-day lookback) must be rejected when 400-day lookback requested.

    Single failure reason: Cache validated only latest bar date, not first date / bar count.
    """
    # Patch cache dir to tmp_path
    monkeypatch.setattr(bars, "_cache_dir", lambda: tmp_path)

    # Create a cache file with 251 bars (365-day lookback)
    # Make sure latest bar is RECENT so cache freshness check passes
    today = date.today()

    # Create 251 business days ending TODAY
    # This simulates a cache created with 365-day lookback that's still "fresh"
    dates_365 = pd.date_range(end=today, periods=251, freq='B')
    df_365 = pd.DataFrame({
        'Date': dates_365,
        'Open': 100.0,
        'High': 101.0,
        'Low': 99.0,
        'Close': 100.5,
        'Volume': 1000
    }).set_index('Date')

    # Save to cache
    bars.save_bars_to_cache('TEST', df_365)

    # Verify cache was written
    cache_path = tmp_path / 'TEST.csv'
    assert cache_path.exists()

    # Request 400-day lookback - cache should be REJECTED (too short)
    # But current implementation will ACCEPT it (only checks latest date)
    # This is the bug we're fixing.

    # Mock fetch to return full 400-day data (275 business days ending today)
    dates_400 = pd.date_range(end=today, periods=275, freq='B')
    df_400 = pd.DataFrame({
        'Date': dates_400,
        'Open': 100.0,
        'High': 101.0,
        'Low': 99.0,
        'Close': 100.5,
        'Volume': 1000
    }).set_index('Date')

    def mock_fetch(symbol, start, end):
        return df_400

    monkeypatch.setattr(bars, 'fetch_daily_bars', mock_fetch)

    # Call get_daily_bars with 400-day lookback
    result = bars.get_daily_bars('TEST', lookback_days=400)

    # Assert we got 400-day data (275 bars), not the cached 365-day data (251 bars)
    # BEFORE FIX: This will fail - we get 251 bars from cache
    # AFTER FIX: This will pass - cache rejected, we get 275 bars from fetch
    assert len(result) == 275, \
        f"Expected 275 bars (400-day lookback), got {len(result)} (cache was not rejected)"

    # Assert first bar is from the 400-day data, not the 365-day cache
    first_date = result.index[0].date()
    expected_first = dates_400[0].date()  # First date from 400-day mock

    # Should match exactly since we're using the mock data
    assert first_date == expected_first, \
        f"First bar date {first_date} != {expected_first} (got cache data instead of fresh fetch)"
