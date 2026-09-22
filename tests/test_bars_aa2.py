"""AA-2: Test cache validation rejects stale cache (last bar too old)."""
import pandas as pd
from datetime import date, timedelta

from atlas.data import bars


def test_cache_ending_two_sessions_early_is_rejected(tmp_path, monkeypatch):
    """A cache whose last bar is 2 trading days old must be rejected.
    
    Single failure reason: Cache validation accepts a stale cache whose last bar
    is older than the acceptable staleness threshold.
    """
    # Patch ATLAS_HOME to use tmp_path
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    
    # Today is 2026-09-22 (Monday)
    today = date(2026, 9, 22)
    
    # Create cache ending on 2026-09-18 (Friday) - 2 trading days old
    # (Weekend doesn't count as trading days)
    # So this cache is missing Mon 9/21 and Tue 9/22 bars
    cache_end = date(2026, 9, 18)
    dates = pd.date_range(end=cache_end, periods=260, freq='B')
    
    df_stale = pd.DataFrame({
        "Date": dates,
        "Open": 100.0,
        "High": 105.0,
        "Low": 99.0,
        "Close": 104.0,
        "Volume": 1000000,
    }).set_index("Date")
    
    bars.save_bars_to_cache("AAPL", df_stale)
    
    # Mock date.today() to return our test date
    import atlas.data.bars as bars_module
    original_date = bars_module.date
    
    class MockDate:
        @staticmethod
        def today():
            return today
    
    monkeypatch.setattr(bars_module, "date", MockDate)
    
    # Mock fetch to detect if cache was used or fetch was called
    fetch_called = []
    
    def mock_fetch(symbol, start, end):
        fetch_called.append(symbol)
        # Return fresh data with today's bar
        dates_fresh = pd.date_range(end=today, periods=260, freq='B')
        return pd.DataFrame({
            "Date": dates_fresh,
            "Open": 100.0,
            "High": 105.0,
            "Low": 99.0,
            "Close": 104.0,
            "Volume": 1000000,
        }).set_index("Date")
    
    monkeypatch.setattr("atlas.data.bars.fetch_daily_bars", mock_fetch)
    
    # Try to get bars
    result = bars.get_daily_bars("AAPL")
    
    # Assert fetch was called (cache was rejected because last bar is 2 trading days old)
    assert len(fetch_called) > 0, \
        "Cache ending 2 trading days early should be rejected, but fetch was not called"
    
    # Assert result has current bars
    assert result.index[-1].date() == today, \
        f"Expected last bar to be {today}, got {result.index[-1].date()}"
