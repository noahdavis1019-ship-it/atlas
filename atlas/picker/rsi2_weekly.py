"""RSI(2) oversold on weekly bars — weekly horizon strategy.

Strategy:
  - RSI(2) on weekly bars < 10 (extreme oversold)
  - Weekly bars resampled from daily (rule: never fetch weekly bars)
  - Exit after 10-30 sessions (2-6 weeks)
  - Horizon: weekly (hold ~2–6 weeks)

Based on validated signal from stock_screener research.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import pandas as pd


RSI_PERIOD = 2
RSI_THRESHOLD = 10
EXIT_SESSIONS_MIN = 10  # 2 weeks
EXIT_SESSIONS_MAX = 30  # 6 weeks
MIN_WEEKLY_HISTORY = 30  # Require 30 completed weeks before evaluating (v1 scar: degenerate RSI on <30 bars)


def _resample_to_weekly(daily_bars: pd.DataFrame) -> pd.DataFrame:
    """Resample daily bars to weekly (rule: weekly bars are resampled from daily).

    Args:
        daily_bars: DataFrame with Date index and OHLCV columns

    Returns:
        DataFrame with COMPLETED weekly bars only (in-progress week dropped)

    v1 defect: resampling includes the current incomplete week. If today is Thursday,
    the last bucket holds Mon-Thu and will change at Friday's close.
    Fix: drop the final bucket (current incomplete week).
    """
    if daily_bars.empty:
        return daily_bars

    # Resample to week-ending (W) frequency
    # OHLC: first/max/min/last, Volume: sum
    weekly = daily_bars.resample('W').agg({
        'Open': 'first',
        'High': 'max',
        'Low': 'min',
        'Close': 'last',
        'Volume': 'sum'
    }).dropna()

    # Drop the last (incomplete) week
    # The final bucket is the current week in progress; it will change as new days arrive
    if len(weekly) > 0:
        weekly = weekly.iloc[:-1]

    return weekly


def _rsi(close: pd.Series, period: int = 2) -> pd.Series:
    """Compute RSI indicator.

    RSI = 100 - (100 / (1 + RS))
    where RS = average gain / average loss over period

    Range: 0 (oversold) to 100 (overbought)

    Note: Returns NaN for positions where RSI cannot be computed. Caller must handle.
    """
    delta = close.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()

    rs = gain / loss.replace(0, 1e-10)  # Avoid division by zero
    rsi = 100 - (100 / (1 + rs))
    return rsi  # Do NOT fillna - undefined values should remain NaN


def scan_symbol(symbol: str, daily_bars: pd.DataFrame) -> Optional[Dict]:
    """Evaluate one symbol for RSI(2) weekly oversold signal.

    Args:
        symbol: Ticker symbol
        daily_bars: DataFrame with Date index and columns: Open, High, Low, Close, Volume

    Returns:
        Signal dict if triggered, else None
        Format: {
            "symbol": str,
            "strategy": "rsi2_weekly",
            "horizon": "weekly",
            "rsi": float,
            "close": float,
            "note": str
        }

    Requires MIN_WEEKLY_HISTORY (30) completed weekly bars. With RSI(2), if there are
    only 2-3 weeks, RSI is computable but meaningless. If both deltas are negative,
    gain=0 exactly, so rsi=0.0 exactly - NOT "extreme oversold", just degenerate math.
    """
    if daily_bars.empty or len(daily_bars) < 14:  # Need at least 2 weeks of daily data
        return None

    try:
        # Resample to weekly (drops incomplete current week)
        weekly = _resample_to_weekly(daily_bars)

        # Require minimum history for valid RSI
        if weekly.empty or len(weekly) < MIN_WEEKLY_HISTORY:
            return None

        # Calculate RSI(2) on weekly bars
        rsi = _rsi(weekly['Close'], RSI_PERIOD)

        # Use last completed weekly bar (after dropping incomplete week, -1 is safe)
        i = -1
        px = float(weekly['Close'].iloc[i])
        rsi_val = rsi.iloc[i]

        # Check if RSI is valid (not NaN)
        if pd.isna(rsi_val):
            return None

        rsi_val = float(rsi_val)

        if rsi_val < RSI_THRESHOLD:
            return {
                "symbol": symbol,
                "strategy": "rsi2_weekly",
                "horizon": "weekly",
                "rsi": round(rsi_val, 1),
                "close": round(px, 2),
                "note": f"RSI(2) weekly {rsi_val:.1f} < {RSI_THRESHOLD} (extreme oversold)",
            }

        return None
    except Exception:
        return None


def scan_universe(universe: List[str], bars_by_symbol: Dict[str, pd.DataFrame]) -> List[Dict]:
    """Scan all symbols in universe for weekly signals, return signals.

    Args:
        universe: List of ticker symbols to scan
        bars_by_symbol: Dict mapping symbol -> daily bars DataFrame

    Returns:
        List of signal dicts (one per triggered symbol)
    """
    signals = []
    for symbol in universe:
        bars = bars_by_symbol.get(symbol)
        if bars is None or bars.empty:
            continue

        sig = scan_symbol(symbol, bars)
        if sig:
            signals.append(sig)

    return signals
