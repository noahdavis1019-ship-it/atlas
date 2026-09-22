"""Pure functions computing candidate characteristics from bar data.

V-1: Features are computed on the same bars the signal used, as of signal_bar_date.
These describe what a setup looks like — base tightness, volatility regime,
volume, distance from highs, trend — not which ticker it is (characteristics, never tickers).
If a feature can't be computed (too few bars), it is OMITTED (never null or 0).
"""
from __future__ import annotations

from typing import Dict, Optional

import pandas as pd
import numpy as np


def atr20_pct(df: pd.DataFrame) -> Optional[float]:
    """ATR(20) as ratio to close.

    Measures: Absolute volatility normalized by price. Higher = more volatile.
    Why: Breakout learner needs to know if a base is tight or noisy.

    Y-4: Returns ratio (e.g., 0.0267) not percentage (e.g., 2.67) for consistency with other features.
    """
    if len(df) < 20:
        return None

    # ATR = average of true range over 20 bars
    # True range = max(high - low, abs(high - prev_close), abs(low - prev_close))
    high = df['High']
    low = df['Low']
    close = df['Close']

    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(20).mean().iloc[-1]

    # Y-4: Return ratio (0.0267) not percentage (2.67)
    return round(atr / close.iloc[-1], 4) if not np.isnan(atr) else None


def atr20_pctile_252(df: pd.DataFrame) -> Optional[float]:
    """ATR(20) percentile within its own trailing 252 bars.
    
    Measures: Is current volatility high or low relative to the past year?
    Why: Breakouts from low-volatility bases have different characteristics than high-volatility ones.
    """
    if len(df) < 252 + 20:  # Need 252 bars + 20 for ATR
        return None
    
    # Compute ATR for last 252 bars
    high = df['High']
    low = df['Low']
    close = df['Close']
    
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr_series = tr.rolling(20).mean()
    
    # Get last 252 ATR values
    atr_window = atr_series.iloc[-252:]
    current_atr = atr_window.iloc[-1]
    
    if np.isnan(current_atr):
        return None
    
    # Percentile rank (0-100)
    percentile = (atr_window < current_atr).sum() / len(atr_window) * 100
    return round(percentile, 1)


def bb_width_pctile_126(df: pd.DataFrame) -> Optional[float]:
    """Bollinger(20,2) bandwidth percentile over trailing 126 bars.
    
    Measures: Is the base tight or wide relative to recent history?
    Why: Tight bases (low BB width percentile) precede stronger breakouts.
    """
    if len(df) < 126 + 20:
        return None
    
    # Bollinger Bands: 20-period SMA ± 2 standard deviations
    close = df['Close']
    sma = close.rolling(20).mean()
    std = close.rolling(20).std()
    
    # Bandwidth = (upper - lower) / middle
    bb_width = (4 * std) / sma  # (sma + 2*std) - (sma - 2*std) = 4*std
    
    # Get last 126 bandwidth values
    width_window = bb_width.iloc[-126:]
    current_width = width_window.iloc[-1]
    
    if np.isnan(current_width):
        return None
    
    percentile = (width_window < current_width).sum() / len(width_window) * 100
    return round(percentile, 1)


def range20_atr(df: pd.DataFrame) -> Optional[float]:
    """(max High - min Low over prior 20 bars) / ATR(20).
    
    Measures: How much price range the base covers, normalized by volatility.
    Why: Distinguishes tight consolidation (low value) from wide choppy bases (high value).
    """
    if len(df) < 20:
        return None
    
    # Range over last 20 bars
    high_20 = df['High'].iloc[-20:]
    low_20 = df['Low'].iloc[-20:]
    range_20 = high_20.max() - low_20.min()
    
    # ATR(20)
    high = df['High']
    low = df['Low']
    close = df['Close']
    
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(20).mean().iloc[-1]
    
    if np.isnan(atr) or atr == 0:
        return None
    
    return round(range_20 / atr, 2)


def bars_since_52w_high(df: pd.DataFrame) -> Optional[int]:
    """Bars since the last close at a 52-week high.
    
    Measures: How long since this symbol was at peak strength.
    Why: Breakouts near all-time/52-week highs have different dynamics than deep pullbacks.
    """
    if len(df) < 252:
        return None
    
    # Get last 252 bars (approx 52 weeks)
    close_252 = df['Close'].iloc[-252:]
    high_52w = close_252.max()
    
    # Find last bar where close == 52w high
    matches = (close_252 == high_52w)
    if not matches.any():
        return None
    
    last_high_idx = matches[::-1].idxmax()  # Last occurrence
    bars_since = len(close_252) - close_252.index.get_loc(last_high_idx) - 1
    
    return int(bars_since)


def dist_52w_high_pct(df: pd.DataFrame) -> Optional[float]:
    """(close / 52-week high close) - 1, as percentage.
    
    Measures: How far below the 52-week high we are.
    Why: Breakouts from -5% vs -50% have different risk/reward profiles.
    """
    if len(df) < 252:
        return None
    
    close_252 = df['Close'].iloc[-252:]
    high_52w = close_252.max()
    current_close = close_252.iloc[-1]
    
    if high_52w == 0:
        return None
    
    return round(((current_close / high_52w) - 1) * 100, 2)


def above_ema200(df: pd.DataFrame) -> Optional[bool]:
    """Is close above EMA(200)?
    
    Measures: Long-term trend direction.
    Why: Breakouts above EMA200 are with-trend; below are counter-trend.
    """
    if len(df) < 200:
        return None
    
    close = df['Close']
    ema200 = close.ewm(span=200, adjust=False).mean().iloc[-1]
    current_close = close.iloc[-1]
    
    if np.isnan(ema200):
        return None
    
    return bool(current_close > ema200)


def vol_ratio_20(df: pd.DataFrame) -> Optional[float]:
    """volume / mean volume over prior 20 bars.
    
    Measures: Is today's volume elevated or subdued?
    Why: Breakouts on high relative volume are more significant.
    """
    if len(df) < 20:
        return None
    
    volume = df['Volume']
    mean_vol_20 = volume.iloc[-21:-1].mean()  # Prior 20 bars (exclude current)
    current_vol = volume.iloc[-1]
    
    if mean_vol_20 == 0 or np.isnan(mean_vol_20):
        return None
    
    return round(current_vol / mean_vol_20, 2)


def dollar_vol_20(df: pd.DataFrame) -> Optional[float]:
    """Mean(close * volume) over prior 20 bars.
    
    Measures: Dollar liquidity.
    Why: Prevents ranking illiquid names that can't be exited cleanly.
    """
    if len(df) < 20:
        return None
    
    close = df['Close']
    volume = df['Volume']
    dollar_vol = (close * volume).iloc[-20:].mean()
    
    if np.isnan(dollar_vol):
        return None
    
    return round(dollar_vol, 0)


def compute_features(df: pd.DataFrame) -> Dict[str, any]:
    """Compute all features for a symbol's bar data.
    
    Args:
        df: DataFrame with DatetimeIndex and columns: Open, High, Low, Close, Volume
        
    Returns:
        Dict of feature_name -> value. Features that can't be computed are OMITTED.
    """
    features = {}
    
    # Compute each feature; only include if not None
    if (val := atr20_pct(df)) is not None:
        features["atr20_pct"] = val
    if (val := atr20_pctile_252(df)) is not None:
        features["atr20_pctile_252"] = val
    if (val := bb_width_pctile_126(df)) is not None:
        features["bb_width_pctile_126"] = val
    if (val := range20_atr(df)) is not None:
        features["range20_atr"] = val
    if (val := bars_since_52w_high(df)) is not None:
        features["bars_since_52w_high"] = val
    if (val := dist_52w_high_pct(df)) is not None:
        features["dist_52w_high_pct"] = val
    if (val := above_ema200(df)) is not None:
        features["above_ema200"] = val
    if (val := vol_ratio_20(df)) is not None:
        features["vol_ratio_20"] = val
    if (val := dollar_vol_20(df)) is not None:
        features["dollar_vol_20"] = val
    
    return features
