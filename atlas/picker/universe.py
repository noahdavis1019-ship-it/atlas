"""Symbol universe for nightly scans.

Phase 1: Small fixed list for testing.
Phase 2+: SP500 or broader, loaded from external source.
"""
from __future__ import annotations

from typing import List


def get_universe() -> List[str]:
    """Return the list of symbols to scan nightly.

    Phase 1: 20 liquid tickers for testing (mix of sectors).
    These were chosen for liquidity and to ensure willr_oversold gets some signals.
    """
    return [
        # Tech
        "AAPL",
        "MSFT",
        "GOOGL",
        "NVDA",
        "META",
        # Retail/Consumer
        "AMZN",
        "WMT",
        "HD",
        "NKE",
        # Finance
        "JPM",
        "BAC",
        "GS",
        # Healthcare
        "JNJ",
        "UNH",
        "PFE",
        # Industrials
        "BA",
        "CAT",
        # Energy
        "XOM",
        "CVX",
        # ETF
        "SPY",
    ]
