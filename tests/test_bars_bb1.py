"""BB-1: Tests for batch fetch pagination and validation."""
import pandas as pd
from datetime import date, timedelta
from unittest.mock import Mock, patch

from atlas.data import bars


def test_paginated_response_yields_all_symbols(tmp_path, monkeypatch):
    """Batch fetch with paginated response returns all symbols' bars.

    Single failure reason: Code does not follow next_page_token, losing symbols
    in pages 2+.
    """
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    monkeypatch.setenv("ALPACA_API_KEY_ID", "PKTEST")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "SECRET")
    
    # Mock response with 2 pages
    page1_data = {
        "bars": {
            "AAPL": [{"t": "2026-09-20T00:00:00Z", "o": 150, "h": 151, "l": 149, "c": 150, "v": 1000}],
            "MSFT": [{"t": "2026-09-20T00:00:00Z", "o": 300, "h": 301, "l": 299, "c": 300, "v": 2000}],
        },
        "next_page_token": "page2_token"
    }
    
    page2_data = {
        "bars": {
            "GOOGL": [{"t": "2026-09-20T00:00:00Z", "o": 100, "h": 101, "l": 99, "c": 100, "v": 3000}],
        }
        # No next_page_token - final page
    }
    
    call_count = [0]
    
    def mock_request_get(url, headers, params, timeout):
        call_count[0] += 1
        mock_resp = Mock()
        mock_resp.status_code = 200
        
        if call_count[0] == 1:
            # First call - return page 1
            mock_resp.json.return_value = page1_data
        else:
            # Second call with page_token - return page 2
            assert "page_token" in params, "Second request must include page_token param"
            assert params["page_token"] == "page2_token"
            mock_resp.json.return_value = page2_data
        
        return mock_resp
    
    with patch("atlas.data.bars.requests.get", side_effect=mock_request_get):
        today = date.today()
        start = today - timedelta(days=30)
        result = bars.fetch_daily_bars_batch(["AAPL", "MSFT", "GOOGL"], start, today)
    
    # All 3 symbols must be in result (not just the 2 from page 1)
    assert set(result.keys()) == {"AAPL", "MSFT", "GOOGL"}, \
        f"Expected all 3 symbols, got {set(result.keys())}"
    assert len(result["AAPL"]) > 0
    assert len(result["MSFT"]) > 0
    assert len(result["GOOGL"]) > 0


def test_empty_frame_counted_as_fetch_failed(tmp_path, monkeypatch, frozen_today):
    """Empty frame is counted as fetch_failed, not evaluated-and-not-crossed.

    Single failure reason: Empty frames are included in results dict, causing
    scan to evaluate them as "no signal" instead of data outage (rule 6).
    """
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    monkeypatch.setenv("ALPACA_API_KEY_ID", "PKTEST")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "SECRET")
    
    # Create cache with valid data for AAPL
    today = frozen_today
    dates = pd.date_range(end=today, periods=260, freq='B')
    df_valid = pd.DataFrame({
        "Date": dates,
        "Open": 100.0, "High": 105.0, "Low": 99.0, "Close": 104.0, "Volume": 1000000,
    }).set_index("Date")
    bars.save_bars_to_cache("AAPL", df_valid)
    
    # Mock batch fetch returning empty frame for MSFT
    def mock_fetch_batch(symbols, start, end, batch_size=100):
        # AAPL from cache, MSFT returns empty
        return {
            "MSFT": pd.DataFrame(columns=["Date", "Open", "High", "Low", "Close", "Volume"]).set_index("Date")
        }
    
    # Mock individual retry also returning empty
    def mock_fetch_individual(symbol, start, end):
        return pd.DataFrame(columns=["Date", "Open", "High", "Low", "Close", "Volume"]).set_index("Date")
    
    with patch("atlas.data.bars.fetch_daily_bars_batch", side_effect=mock_fetch_batch):
        with patch("atlas.data.bars.fetch_daily_bars", side_effect=mock_fetch_individual):
            result = bars.get_daily_bars_batch(["AAPL", "MSFT"])
    
    # AAPL from cache should be in results
    assert "AAPL" in result, "AAPL should be in results (from cache)"
    
    # MSFT with empty frame should NOT be in results (fetch failure)
    assert "MSFT" not in result, \
        "MSFT with empty frame should be omitted from results (fetch_failed, not no_signal)"


def test_stale_last_date_rejected_and_retried(tmp_path, monkeypatch, frozen_today):
    """Symbol whose last bar is 2+ days old is rejected and retried.

    Single failure reason: Validation does not check last bar date, accepting
    stale data that makes signals use outdated prices.
    """
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    monkeypatch.setenv("ALPACA_API_KEY_ID", "PKTEST")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "SECRET")
    
    today = frozen_today
    stale_date = today - timedelta(days=3)  # 3 days old
    
    # Mock batch fetch returning stale frame
    def mock_fetch_batch(symbols, start, end, batch_size=100):
        dates_stale = pd.date_range(end=stale_date, periods=260, freq='B')
        df_stale = pd.DataFrame({
            "Date": dates_stale,
            "Open": 100.0, "High": 105.0, "Low": 99.0, "Close": 104.0, "Volume": 1000000,
        }).set_index("Date")
        return {"AAPL": df_stale}
    
    # Mock individual retry returning fresh frame
    retry_called = [False]
    def mock_fetch_individual(symbol, start, end):
        retry_called[0] = True
        dates_fresh = pd.date_range(end=today, periods=260, freq='B')
        return pd.DataFrame({
            "Date": dates_fresh,
            "Open": 100.0, "High": 105.0, "Low": 99.0, "Close": 104.0, "Volume": 1000000,
        }).set_index("Date")
    
    with patch("atlas.data.bars.fetch_daily_bars_batch", side_effect=mock_fetch_batch):
        with patch("atlas.data.bars.fetch_daily_bars", side_effect=mock_fetch_individual):
            result = bars.get_daily_bars_batch(["AAPL"])
    
    # Retry must have been called
    assert retry_called[0], "Individual retry must be called for stale frame"
    
    # Result must have fresh data (from retry)
    assert "AAPL" in result, "AAPL should be in results after retry"
    # The fresh frame ends on the last business day <= today (Friday on a weekend);
    # comparing with date.today() failed every Saturday and Sunday.
    last_session = pd.date_range(end=today, periods=1, freq='B')[0].date()
    assert result["AAPL"].index[-1].date() == last_session, \
        f"Last bar must be the latest session after retry, got {result['AAPL'].index[-1].date()}"
