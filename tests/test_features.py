"""Test V-1: Characteristics features module.

Pure functions of bar data describing candidate characteristics.
"""
from __future__ import annotations

import pandas as pd
import numpy as np
import pytest

from atlas.picker import features


def test_atr20_pct_known_answer():
    """ATR(20) as ratio: hand-built frame with known answer."""
    # Build a simple 25-bar frame with predictable ATR
    dates = pd.date_range("2026-01-01", periods=25, freq="D")

    # Simple case: constant $1 true range, close at $100
    df = pd.DataFrame({
        "High": [101.0] * 25,
        "Low": [100.0] * 25,
        "Close": [100.0] * 25,
        "Volume": [1000000] * 25
    }, index=dates)

    result = features.atr20_pct(df)

    # ATR should be 1.0 (constant $1 range), close is 100
    # ATR ratio = 1.0 / 100.0 = 0.01
    assert result == 0.01, f"Expected 0.01 ratio, got {result}"


def test_atr20_pctile_252_known_answer():
    """ATR percentile: hand-built frame with known answer."""
    # Build 280-bar frame with known ATR pattern
    dates = pd.date_range("2026-01-01", periods=280, freq="D")
    
    # Low volatility for first 251 bars, high volatility for last bar
    # This makes the current ATR at 100th percentile
    highs = [101.0] * 279 + [110.0]
    lows = [100.0] * 279 + [100.0]
    closes = [100.0] * 280
    
    df = pd.DataFrame({
        "High": highs,
        "Low": lows,
        "Close": closes,
        "Volume": [1000000] * 280
    }, index=dates)
    
    result = features.atr20_pctile_252(df)
    
    # Last ATR should be higher than all previous, so percentile near 100
    assert result is not None
    assert result > 90, f"Expected percentile > 90, got {result}"


def test_bb_width_pctile_126_known_answer():
    """Bollinger bandwidth percentile: hand-built frame."""
    # Build 150-bar frame with known BB width pattern
    dates = pd.date_range("2026-01-01", periods=150, freq="D")
    
    # Low volatility (tight BB) for first bars, higher volatility at end
    closes = [100.0] * 20 + [100.0 + i * 0.1 for i in range(130)]
    
    df = pd.DataFrame({
        "High": [c + 1.0 for c in closes],
        "Low": [c - 1.0 for c in closes],
        "Close": closes,
        "Volume": [1000000] * 150
    }, index=dates)
    
    result = features.bb_width_pctile_126(df)
    assert result is not None


def test_range20_atr_known_answer():
    """Range/ATR ratio: hand-built frame."""
    dates = pd.date_range("2026-01-01", periods=25, freq="D")
    
    # Tight range with consistent ATR
    df = pd.DataFrame({
        "High": [101.0] * 25,
        "Low": [100.0] * 25,
        "Close": [100.5] * 25,
        "Volume": [1000000] * 25
    }, index=dates)
    
    result = features.range20_atr(df)
    
    # Range over 20 bars = 101 - 100 = 1.0
    # ATR = 1.0
    # Ratio should be 1.0
    assert result == 1.0, f"Expected 1.0, got {result}"


def test_bars_since_52w_high_known_answer():
    """Bars since 52w high: hand-built frame."""
    dates = pd.date_range("2026-01-01", periods=260, freq="D")
    
    # High at bar 250 (10 bars ago), lower since
    closes = [100.0] * 250 + [105.0] + [104.0] * 9
    
    df = pd.DataFrame({
        "High": [c + 1.0 for c in closes],
        "Low": [c - 1.0 for c in closes],
        "Close": closes,
        "Volume": [1000000] * 260
    }, index=dates)
    
    result = features.bars_since_52w_high(df)
    assert result == 9, f"Expected 9 bars since high, got {result}"


def test_dist_52w_high_pct_known_answer():
    """Distance from 52w high: hand-built frame."""
    dates = pd.date_range("2026-01-01", periods=260, freq="D")
    
    # High at 100, current at 95 = -5%
    closes = [100.0] * 250 + [95.0] * 10
    
    df = pd.DataFrame({
        "High": [c + 1.0 for c in closes],
        "Low": [c - 1.0 for c in closes],
        "Close": closes,
        "Volume": [1000000] * 260
    }, index=dates)
    
    result = features.dist_52w_high_pct(df)
    assert result == -5.0, f"Expected -5.0%, got {result}"


def test_above_ema200_known_answer():
    """Above EMA200: hand-built frame."""
    dates = pd.date_range("2026-01-01", periods=210, freq="D")
    
    # Price at 100 for 200 bars, then jump to 110
    # EMA200 will be close to 100, so 110 is above
    closes = [100.0] * 200 + [110.0] * 10
    
    df = pd.DataFrame({
        "High": [c + 1.0 for c in closes],
        "Low": [c - 1.0 for c in closes],
        "Close": closes,
        "Volume": [1000000] * 210
    }, index=dates)
    
    result = features.above_ema200(df)
    assert result is True, f"Expected True (above EMA200), got {result}"


def test_vol_ratio_20_known_answer():
    """Volume ratio: hand-built frame."""
    dates = pd.date_range("2026-01-01", periods=25, freq="D")
    
    # Volume at 1M for first 20 bars, 2M for last bar = 2.0x
    volumes = [1000000] * 24 + [2000000] * 1
    
    df = pd.DataFrame({
        "High": [101.0] * 25,
        "Low": [100.0] * 25,
        "Close": [100.0] * 25,
        "Volume": volumes
    }, index=dates)
    
    result = features.vol_ratio_20(df)
    assert result == 2.0, f"Expected 2.0, got {result}"


def test_dollar_vol_20_known_answer():
    """Dollar volume: hand-built frame."""
    dates = pd.date_range("2026-01-01", periods=25, freq="D")
    
    # Close at 100, volume at 1M = $100M dollar volume
    df = pd.DataFrame({
        "High": [101.0] * 25,
        "Low": [100.0] * 25,
        "Close": [100.0] * 25,
        "Volume": [1000000] * 25
    }, index=dates)
    
    result = features.dollar_vol_20(df)
    assert result == 100000000.0, f"Expected 100M, got {result}"


def test_identical_bars_identical_features():
    """Two tickers with byte-identical bars produce identical features."""
    dates = pd.date_range("2026-01-01", periods=280, freq="D")
    
    # Create identical bar data
    bar_data = pd.DataFrame({
        "High": [101.0] * 280,
        "Low": [100.0] * 280,
        "Close": [100.5] * 280,
        "Volume": [1000000] * 280
    }, index=dates)
    
    # Compute features for "AAPL"
    features_aapl = features.compute_features(bar_data.copy())
    
    # Compute features for "SPY" with identical bars
    features_spy = features.compute_features(bar_data.copy())
    
    # Features should be byte-identical (characteristics, never tickers)
    assert features_aapl == features_spy, \
        f"Identical bars must produce identical features.\nAAPL: {features_aapl}\nSPY: {features_spy}"


def test_insufficient_bars_omits_252bar_feature():
    """A 100-bar frame omits the 252-bar feature."""
    dates = pd.date_range("2026-01-01", periods=100, freq="D")
    
    df = pd.DataFrame({
        "High": [101.0] * 100,
        "Low": [100.0] * 100,
        "Close": [100.0] * 100,
        "Volume": [1000000] * 100
    }, index=dates)
    
    result = features.compute_features(df)
    
    # 252-bar features should be omitted
    assert "atr20_pctile_252" not in result, \
        "atr20_pctile_252 should be omitted with only 100 bars"
    assert "bars_since_52w_high" not in result, \
        "bars_since_52w_high should be omitted with only 100 bars"
    assert "dist_52w_high_pct" not in result, \
        "dist_52w_high_pct should be omitted with only 100 bars"
    
    # 20-bar features should be present
    assert "atr20_pct" in result, "atr20_pct should be present"
    assert "vol_ratio_20" in result, "vol_ratio_20 should be present"
    assert "dollar_vol_20" in result, "dollar_vol_20 should be present"


def test_atr20_pct_returns_ratio_not_percentage():
    """Y-4: atr20_pct returns ratio (e.g., 0.0267) not percentage (e.g., 2.67).

    Single failure reason: atr20_pct multiplied by 100 (percentage) instead of returning raw ratio.
    """
    import pandas as pd
    from datetime import date, timedelta
    from atlas.picker import features

    # Create realistic price data with volatility
    today = date.today()
    dates = pd.date_range(end=today, periods=50, freq='B')

    # Price around $100 with $2 daily range (2% ATR)
    df = pd.DataFrame({
        "Date": dates,
        "Open": [98.0, 102.0] * 25,  # Alternating
        "High": [103.0] * 50,
        "Low": [97.0] * 50,
        "Close": [100.0] * 50,
        "Volume": [1000000] * 50
    }, index=dates)

    result = features.compute_features(df)

    # ATR should be a ratio (< 1.0), not a percentage (> 1.0)
    assert "atr20_pct" in result, "atr20_pct should be computed"
    atr = result["atr20_pct"]

    # With $6 range and $100 close, ATR/close ~ 0.06 (ratio), not 6.0 (percentage)
    assert atr < 1.0, \
        f"atr20_pct should be a ratio (< 1.0), got {atr} (percentage?)"
    assert 0.01 < atr < 0.20, \
        f"atr20_pct should be ~0.06 for this data, got {atr}"
