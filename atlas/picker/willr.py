"""Williams %R oversold strategy — ported from stock_screener.

Strategy:
  - Williams %R(14) < -95 (extreme oversold)
  - Daily bars (NOT weekly)
  - Exit after 5 sessions

From stock_screener/signals/willr_oversold.py (deployed configuration).
Backtest metrics (pre-2015-12-31): PF 1.5043, after_costs 1.4309, n_trades 77,356, exposure 19.43%
Panel: panel_free_v1/daily

NOTE: Under correct DSR scale term (cross-sectional std = 0.5656), haircut is 1.3784
and ZERO specs graduate. willr_oversold is NOT validated. Deployed for forward evidence
collection to support strategy research.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import pandas as pd


WILLR_PERIOD = 14
WILLR_THRESHOLD = -95
EXIT_SESSIONS = 5  # Close after 5 trading days

# V-2: Strategy version - bump on ANY change to entry, exit, filter, or ranking logic
# DD-1: @1 → @2 — ranking changed to tie-break by range20_atr then hash(symbol+date)
STRATEGY_VERSION = "willr_oversold@2"


def _willr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    """Compute Williams %R indicator.

    Williams %R = ((Highest High - Close) / (Highest High - Lowest Low)) * -100

    Range: -100 (oversold) to 0 (overbought)
    """
    hh = high.rolling(period).max()
    ll = low.rolling(period).min()
    wr = ((hh - close) / (hh - ll)) * -100
    return wr.fillna(-50)  # neutral default


def scan_symbol(symbol: str, daily_bars: pd.DataFrame) -> Optional[Dict]:
    """Evaluate one symbol for Williams %R oversold signal.

    Args:
        symbol: Ticker symbol
        daily_bars: DataFrame with Date index and columns: Open, High, Low, Close, Volume

    Returns:
        Signal dict if triggered, else None
        Format: {
            "symbol": str,
            "strategy": "willr_oversold",
            "willr": float,
            "close": float,
            "signal_bar_date": str (YYYY-MM-DD),
            "note": str
        }
    """
    if daily_bars.empty or len(daily_bars) < WILLR_PERIOD + 5:
        return None

    try:
        h, l, c = daily_bars["High"], daily_bars["Low"], daily_bars["Close"]
        wr = _willr(h, l, c, WILLR_PERIOD)

        # Use last completed bar
        i = -1
        px = float(c.iloc[i])
        wr_val = float(wr.iloc[i])
        # U-7: signal_bar_date is the date of the completed bar we scored on
        signal_bar_date = daily_bars.index[i].date().isoformat()

        if wr_val < WILLR_THRESHOLD:
            return {
                "symbol": symbol,
                "strategy": "willr_oversold",
                "strategy_version": STRATEGY_VERSION,  # V-2: Version tracking
                "horizon": "daily",
                "willr": round(wr_val, 1),
                "close": round(px, 2),
                "signal_bar_date": signal_bar_date,  # U-7: Date of completed bar signal fired on
                "note": f"Williams %R {wr_val:.1f} < {WILLR_THRESHOLD} (extreme oversold)",
            }

        return None
    except Exception:
        return None


def scan_universe(universe: List[str], bars_by_symbol: Dict[str, pd.DataFrame]) -> List[Dict]:
    """Scan all symbols in universe, return signals.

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
