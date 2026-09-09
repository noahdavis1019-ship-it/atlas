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
from atlas.picker import rsi2_weekly, universe, willr
from atlas.record.store import Store


MAX_POSITION_COUNT = 1  # Phase 1-4: only one position at a time


def nightly_scan(store: Store, broker: Broker) -> Dict:
    """Run the nightly scan: load data → scan → pick → size → submit.

    Market calendar awareness:
    - If market is currently open, proceed normally (assumes running during/after hours)
    - If market is closed, check if it was open today (allows after-hours runs)
    - If weekend/holiday (next_open > 1 day away), skip entirely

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

    # Market calendar check
    # Admissible: trading days (Mon-Fri, non-holidays) after 6 PM ET
    # Rejects: weekends, holidays, market closed >24h
    # Distribution: ~252 trading days/year, ~113 non-trading days
    clk = broker.clock()
    from datetime import datetime, timedelta
    if not clk.is_open:
        # Market closed - check if it's a non-trading day
        now = datetime.now(clk.timestamp.tzinfo)
        next_open = clk.next_open
        hours_until_open = (next_open - now).total_seconds() / 3600

        if hours_until_open > 24:
            # Weekend or holiday - skip entirely
            reasons.append(f"market_closed: next open in {hours_until_open:.1f}h (weekend/holiday)")
            return report
        # Else: market closed today but was open earlier (after-hours run) - proceed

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

    # Scan for signals - both horizons (Phase 4)
    # Daily horizon: willr_oversold
    daily_signals = willr.scan_universe(syms, bars_by_symbol)
    # Weekly horizon: rsi2_weekly
    weekly_signals = rsi2_weekly.scan_universe(syms, bars_by_symbol)

    all_signals = daily_signals + weekly_signals
    report["crossed"] = len(all_signals)

    if not all_signals:
        reasons.append("no signals crossed threshold (checked daily + weekly)")
        return report

    # Rank signals by strength
    # For willr: lower is stronger (more oversold)
    # For rsi: lower is stronger (more oversold)
    # Normalize: assign strength score where lower = stronger
    # Admissible: signals that crossed their respective thresholds
    # Rejects: weaker signals
    # Distribution: mix of daily and weekly signals
    def signal_strength(sig: Dict) -> float:
        """Return strength score (lower = stronger/more oversold)."""
        if "willr" in sig:
            return sig["willr"]  # Already negative, lower is stronger
        elif "rsi" in sig:
            return sig["rsi"]  # 0-100, lower is stronger
        return 100  # Fallback for unknown signal types

    ranked = sorted(all_signals, key=signal_strength)
    picked = ranked[0]
    report["passed_filters"] = 1

    # Build reason string based on signal type
    if "willr" in picked:
        metric_str = f"willr={picked['willr']:.1f}"
    elif "rsi" in picked:
        metric_str = f"rsi={picked['rsi']:.1f}"
    else:
        metric_str = "no_metric"

    reasons.append(f"picked {picked['symbol']} {picked.get('horizon', 'daily')} ({metric_str}, strongest of {len(all_signals)} signals)")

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
