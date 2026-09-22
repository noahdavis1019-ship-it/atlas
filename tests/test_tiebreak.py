"""DD-1: Tests for tie-breaking logic in ranking.

Equal willr scores resolve by:
1. Tighter base first (lower range20_atr)
2. Seeded hash of symbol+date as final key

A symbol with no range20_atr sorts after those that have one.
"""
from __future__ import annotations

import hashlib
from datetime import date


def test_identical_scores_across_dates_produce_different_selections():
    """26 symbols with identical willr scores across two dates produce different selections.

    Single failure reason: Tie-break is not date-dependent, allowing alphabetical bias
    to persist across dates.
    """
    from atlas.picker.scan import rank_signals

    # 26 symbols (A-Z) all with willr -100.0, different dates
    date1 = "2026-09-18"
    date2 = "2026-09-19"

    signals_day1 = []
    signals_day2 = []

    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        sig1 = {
            "symbol": letter,
            "strategy": "willr_oversold",
            "willr": -100.0,
            "close": 100.0,
            "signal_bar_date": date1,
            "features": {"range20_atr": 1.5}  # All have same range20_atr too
        }
        sig2 = {
            "symbol": letter,
            "strategy": "willr_oversold",
            "willr": -100.0,
            "close": 100.0,
            "signal_bar_date": date2,
            "features": {"range20_atr": 1.5}
        }
        signals_day1.append(sig1)
        signals_day2.append(sig2)

    # Rank both sets
    ranked1 = rank_signals(signals_day1)
    ranked2 = rank_signals(signals_day2)

    # The top pick should differ between dates (hash tie-break ensures this)
    top_day1 = ranked1[0]["symbol"]
    top_day2 = ranked2[0]["symbol"]

    assert top_day1 != top_day2, \
        f"Top pick should differ across dates (got {top_day1} both days due to alphabetical bias)"


def test_tighter_range_wins_two_way_tie():
    """When two symbols tie on willr, the tighter base (lower range20_atr) ranks first.

    Single failure reason: Tie-break does not prefer tighter bases, or uses wrong sort order.
    """
    from atlas.picker.scan import rank_signals

    signals = [
        {
            "symbol": "WIDE",
            "strategy": "willr_oversold",
            "willr": -100.0,
            "close": 100.0,
            "signal_bar_date": "2026-09-18",
            "features": {"range20_atr": 2.5}  # Wider base
        },
        {
            "symbol": "TIGHT",
            "strategy": "willr_oversold",
            "willr": -100.0,
            "close": 100.0,
            "signal_bar_date": "2026-09-18",
            "features": {"range20_atr": 1.2}  # Tighter base
        }
    ]

    ranked = rank_signals(signals)

    # TIGHT should rank first (lower range20_atr)
    assert ranked[0]["symbol"] == "TIGHT", \
        f"Tighter base (range20_atr=1.2) should rank before wider base (2.5), got {ranked[0]['symbol']} first"
    assert ranked[1]["symbol"] == "WIDE"


def test_symbol_without_range20_atr_sorts_after_those_with_it():
    """Symbols without range20_atr sort after those that have it.

    Single failure reason: Missing range20_atr not handled, causing sort error or wrong order.
    """
    from atlas.picker.scan import rank_signals

    signals = [
        {
            "symbol": "NO_RANGE",
            "strategy": "willr_oversold",
            "willr": -100.0,
            "close": 100.0,
            "signal_bar_date": "2026-09-18",
            "features": {}  # No range20_atr
        },
        {
            "symbol": "HAS_RANGE",
            "strategy": "willr_oversold",
            "willr": -100.0,
            "close": 100.0,
            "signal_bar_date": "2026-09-18",
            "features": {"range20_atr": 1.5}
        }
    ]

    ranked = rank_signals(signals)

    # HAS_RANGE should rank first
    assert ranked[0]["symbol"] == "HAS_RANGE", \
        f"Symbol with range20_atr should rank before symbol without it, got {ranked[0]['symbol']} first"
    assert ranked[1]["symbol"] == "NO_RANGE"
