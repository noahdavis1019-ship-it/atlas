"""Nightly runner — scan universe, pick, size, submit.

Phase 1: One position at a time (max_positions=1).
Future phases: Multi-position portfolio.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from atlas.data import bars
from atlas.execute import stocks
from atlas.execute.broker import Broker
from atlas.execute.types import Account
from atlas.picker import universe, willr
from atlas.record.store import Store


MAX_POSITION_COUNT = 1  # Phase 1: only one position at a time


def nightly_scan(store: Store, broker: Broker) -> Dict:
    """Run the nightly scan: load data → scan → pick → size → submit.

    Returns:
        Report dict with stage counts and reasons (for runs.detail)
        Format: {
            "evaluated": int,
            "crossed": int,
            "passed_filters": int,
            "sized": int,
            "submitted": int,
            "filled": int,
            "refused": int,
            "reasons": [str, ...]
        }
    """
    reasons = []
    report = {
        "evaluated": 0,
        "crossed": 0,
        "passed_filters": 0,
        "sized": 0,
        "submitted": 0,
        "filled": 0,
        "refused": 0,
        "reasons": reasons,
    }

    # Check if we already have max positions
    account = broker.account()
    current_positions = broker.positions()

    if len(current_positions) >= MAX_POSITION_COUNT:
        reasons.append(f"max_positions={MAX_POSITION_COUNT} already held")
        return report

    # Load universe
    syms = universe.get_universe()
    report["evaluated"] = len(syms)

    # Fetch bars
    bars_by_symbol: Dict[str, any] = {}
    for sym in syms:
        try:
            df = bars.get_daily_bars(sym, lookback_days=365)
            if not df.empty:
                bars_by_symbol[sym] = df
        except Exception as e:
            reasons.append(f"error: bars fetch failed for {sym}: {e}")

    # Scan for signals
    signals = willr.scan_universe(syms, bars_by_symbol)
    report["crossed"] = len(signals)

    if not signals:
        reasons.append("no signals crossed threshold")
        return report

    # Pick: Phase 1 just takes the first signal (no ranking yet)
    # Future: rank by willr value, sector diversity, etc.
    picked = signals[0]
    report["passed_filters"] = 1

    # Size: Use a fixed fraction of spendable (e.g., 50% for Phase 1)
    # This ensures we have room for future positions
    POSITION_SIZE_PCT = 0.50  # 50% of spendable per position
    # Admissible: Phase 1 has 1 position max, so this is conservative
    # Rejects: positions that would consume >50% of spendable
    # Distribution: based on $2k account → ~$1k per position

    notional = account.spendable * POSITION_SIZE_PCT
    if notional < 10.0:
        reasons.append(f"sized_notional={notional:.2f} < min_trade=10.00")
        report["refused"] += 1
        return report

    report["sized"] = 1

    # Submit
    symbol = picked["symbol"]
    result = stocks.enter(store, broker, symbol, notional)

    if result.filled:
        report["submitted"] = 1
        report["filled"] = 1
    else:
        report["refused"] += 1
        reasons.append(f"submit_failed: {result.text()}")

    return report
