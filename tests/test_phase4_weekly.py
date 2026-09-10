"""Phase 4 tests: weekly horizon strategy (rsi2_weekly)."""
from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import pytest

from atlas.picker import rsi2_weekly


def test_resample_drops_incomplete_week():
    """Weekly resampling must drop the current incomplete week.

    v1 hit this defect: resampling daily bars to weekly puts the current,
    partial week in the last bucket. If today is Thursday, that bucket holds
    Mon-Thu and will change at Friday's close.

    This test feeds daily bars ending mid-week (Thursday) and asserts the
    last weekly bar is from the PRIOR week (ending previous Friday), not
    the current incomplete week.
    """
    # Create daily bars: 3 complete weeks + 4 days of current week (Mon-Thu)
    # Week 1: Jan 1-5 (Mon-Fri)
    # Week 2: Jan 8-12 (Mon-Fri)
    # Week 3: Jan 15-19 (Mon-Fri)
    # Week 4 INCOMPLETE: Jan 22-25 (Mon-Thu only)

    dates = pd.date_range(start="2024-01-01", periods=19, freq="B")  # Business days
    daily_bars = pd.DataFrame({
        "Open": range(100, 119),
        "High": range(101, 120),
        "Low": range(99, 118),
        "Close": range(100, 119),
        "Volume": [1000] * 19,
    }, index=dates)

    # Resample to weekly
    weekly = rsi2_weekly._resample_to_weekly(daily_bars)

    # The last weekly bar should be from the week ending Jan 19 (complete week 3)
    # NOT from the incomplete week 4 (Jan 22-25)
    last_date = weekly.index[-1]

    # Weekly resampling with 'W' ends on Sunday, so week ending Jan 19 (Fri)
    # will be labeled with the following Sunday (Jan 21)
    expected_last_week_end = pd.Timestamp("2024-01-21")

    # Current incomplete week (Jan 22-25) would be labeled Jan 28 (next Sunday)
    # That date should NOT appear in the weekly bars
    incomplete_week_label = pd.Timestamp("2024-01-28")

    assert last_date == expected_last_week_end, (
        f"Expected last weekly bar from {expected_last_week_end} (complete week), "
        f"but got {last_date}"
    )
    assert len(weekly) == 3, f"Expected 3 complete weeks, got {len(weekly)}"
    assert incomplete_week_label not in weekly.index, (
        "Incomplete week should be dropped, not included in weekly bars"
    )


def test_rsi2_requires_minimum_history():
    """RSI(2) weekly strategy must require sufficient history to compute valid RSI.

    With RSI(2), if there are only 2-3 weekly bars, RSI is computable but
    meaningless. Worse: if both deltas are negative, gain=0 exactly, so
    rsi = 100 - 100/1 = 0.0 exactly.

    That is NOT "extreme oversold". It's a degenerate computation on insufficient data.

    Require at least 30 complete weekly bars before evaluating.
    """
    # Create minimal daily history: only 3 complete weeks
    dates = pd.date_range(start="2024-01-01", periods=15, freq="B")  # 3 weeks
    daily_bars = pd.DataFrame({
        "Open": [100] * 15,
        "High": [101] * 15,
        "Low": [99] * 15,
        "Close": list(range(100, 85, -1)),  # Declining prices
        "Volume": [1000] * 15,
    }, index=dates)

    # With only 3 weekly bars, scan_symbol should return None (insufficient history)
    signal = rsi2_weekly.scan_symbol("TEST", daily_bars)

    assert signal is None, (
        "Should return None for insufficient history (< 30 weekly bars), "
        f"but got signal: {signal}"
    )


def test_rsi2_weekly_scans_complete_week_only():
    """Verify scan_symbol evaluates the last COMPLETE week, not current partial week.

    Combines both fixes:
    1. Uses last complete week (i=-1 after dropping incomplete week)
    2. Returns None if insufficient history
    """
    # Create sufficient history: 40 weeks of daily bars
    # Last 2 weeks: declining prices to trigger RSI < 10
    # Current week: incomplete (Mon-Wed only), should be ignored

    num_weeks = 40
    days_per_week = 5
    total_days = num_weeks * days_per_week + 3  # +3 for incomplete current week

    dates = pd.date_range(start="2024-01-01", periods=total_days, freq="B")

    # Flat prices for weeks 1-38, declining for weeks 39-40, then incomplete week 41
    closes = [100] * (38 * 5)  # Weeks 1-38
    closes += [99, 97, 95, 93, 91]  # Week 39: declining
    closes += [90, 88, 86, 84, 82]  # Week 40: declining (should trigger RSI < 10)
    closes += [81, 80, 79]  # Week 41 INCOMPLETE: Mon-Wed only

    daily_bars = pd.DataFrame({
        "Open": closes,
        "High": [c + 1 for c in closes],
        "Low": [c - 1 for c in closes],
        "Close": closes,
        "Volume": [1000] * total_days,
    }, index=dates)

    signal = rsi2_weekly.scan_symbol("TEST", daily_bars)

    # Should get a signal (sufficient history, declining prices in week 40)
    # The evaluated week should be week 40 (last COMPLETE week), not week 41 (incomplete)
    assert signal is not None, "Should find signal from last complete week (week 40)"
    assert signal["symbol"] == "TEST"
    assert signal["strategy"] == "rsi2_weekly"
    assert signal["rsi"] < 10, f"Expected RSI < 10 from week 40, got {signal['rsi']}"

    # The close price should be from week 40's last day (82), NOT week 41's partial data
    # (Week 40 ends on day index 199 = 38*5 + 5 + 5 - 1, close=82)
    assert signal["close"] == 82, (
        f"Expected close from last complete week (82), got {signal['close']}"
    )
