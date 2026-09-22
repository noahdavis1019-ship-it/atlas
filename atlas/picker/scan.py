"""Scanner — evaluate universe and rank signals, record candidates.

Structural split from executor (Q-3): This module has no path to submit_market or
submit_order. It evaluates, ranks, and records candidates only.

Seven-day scanning: Sunday through Friday, this runs whether the market is open or not.
Execution (submit_market calls) happens only on trading days via nightly.py.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

from atlas.data import bars
from atlas.execute.broker import Broker
from atlas.execute.types import AssetFilterError
from atlas.picker import universe, willr


def scan_and_rank(broker: Broker, as_of: str | None = None) -> Tuple[Dict, List[Dict]]:
    """Scan universe, evaluate signals, rank, and return report + ranked signals.

    This is the scanner half of the nightly pipeline. It does NOT submit orders.
    Execution decisions (sizing, submission) belong in nightly.py.

    Args:
        broker: Broker instance for fetching universe and account data
        as_of: X-1: Optional YYYY-MM-DD date for historical scanning. When given,
               truncate bars to last trading day on or before this date to prevent
               future bar leakage.

    Returns:
        Tuple of (report dict, ranked signals list)
        report: {
            "evaluated": int,
            "crossed": int,
            "universe_panel": int,
            "universe_tradable_fractionable": int,
            "universe_snapshot_fetch_failed": int,
            "universe_below_floors": int,
            "universe_above_floors": int,
            "universe_empty": int (1 if empty, else absent),
            "asset_filter_failed": str (error message if failed, else absent),
            "fetch_failed": int (count of symbols that failed bar fetch),
            "reasons": [str, ...]
        }
        ranked: List of signal dicts, sorted by strength (most oversold first)
    """
    reasons = []
    report = {
        "evaluated": 0,
        "crossed": 0,
        "reasons": reasons,
    }

    # Load universe (V2-011a: panel_free_v1 with Alpaca filters)
    # V2-018 Part 5: Catch AssetFilterError and record in report
    try:
        syms, filter_counts = universe.get_universe(broker)
    except AssetFilterError as e:
        # Asset filter failed - set report flag and return empty signals
        reasons.append(f"asset_filter_failed: {e}")
        report["asset_filter_failed"] = str(e)
        report["evaluated"] = 0
        return report, []

    # Report filter step counts
    report["universe_panel"] = filter_counts["panel"]
    report["universe_tradable_fractionable"] = filter_counts["tradable_and_fractionable"]
    report["universe_snapshot_fetch_failed"] = filter_counts["snapshot_fetch_failed"]
    report["universe_below_floors"] = filter_counts["below_floors"]
    report["universe_above_floors"] = filter_counts["above_floors"]

    # V2-018 Part 1+2: Empty universe is a hard failure
    if len(syms) == 0:
        # Determine root cause from filter attrition
        fetch_failed = filter_counts["snapshot_fetch_failed"]
        below_floors = filter_counts["below_floors"]
        tradable = filter_counts["tradable_and_fractionable"]

        if filter_counts["panel"] == 0:
            upstream = "panel_free_v1 returned 0 symbols"
        elif tradable == 0:
            upstream = f"all {filter_counts['panel']} symbols failed tradable+fractionable filter"
        elif fetch_failed == tradable:
            upstream = f"all {tradable} symbols failed snapshot fetch (HTTP 404 or network error)"
        elif fetch_failed > 0 and below_floors == 0:
            upstream = f"{fetch_failed}/{tradable} symbols failed snapshot fetch, 0 below floors"
        elif fetch_failed == 0 and below_floors == tradable:
            upstream = f"all {tradable} symbols below price/volume floors (no fetch failures)"
        elif fetch_failed > 0 and below_floors > 0:
            upstream = f"{fetch_failed}/{tradable} snapshot fetch failed, {below_floors} below floors"
        else:
            upstream = f"unexpected_state: fetch_failed={fetch_failed}, below_floors={below_floors}, tradable={tradable}"

        reasons.append(f"universe_empty: {upstream}")
        report["universe_empty"] = 1
        report["evaluated"] = 0
        return report, []

    # Batch fetch bars
    # V-1: Increased to 400 days to supply >= 260 bars for 252-bar features
    bars_by_symbol = bars.get_daily_bars_batch(syms, lookback_days=400)

    # X-1: If --as-of is given, truncate bars to prevent future leakage
    # When running Monday with --as-of Sunday, bars through Monday are fetched.
    # Truncate to last trading day on or before as_of date so signals use correct bar.
    if as_of:
        from datetime import datetime, timedelta

        # Find last trading day on or before as_of
        as_of_date = datetime.strptime(as_of, "%Y-%m-%d").date()

        # Walk backwards from as_of to find last trading day
        cutoff_date = as_of_date
        while not broker.is_trading_day(cutoff_date.isoformat()):
            cutoff_date -= timedelta(days=1)

        # Truncate each symbol's bars to cutoff_date
        for symbol in bars_by_symbol:
            df = bars_by_symbol[symbol]
            if not df.empty:
                # Filter to bars on or before cutoff_date
                bars_by_symbol[symbol] = df[df.index.date <= cutoff_date]

    # Track fetch failures: symbols in universe but not in bars_by_symbol
    fetch_failed = set(syms) - set(bars_by_symbol.keys())
    if fetch_failed:
        report["fetch_failed"] = len(fetch_failed)
        reasons.append(f"fetch_failed: {len(fetch_failed)} symbols (429 rate limit or errors)")
        for sym in list(fetch_failed)[:5]:
            reasons.append(f"  - {sym}")

    # Only evaluate symbols we successfully fetched bars for
    syms_to_scan = [s for s in syms if s in bars_by_symbol]
    report["evaluated"] = len(syms_to_scan)

    # Scan for signals - single strategy: willr_oversold
    signals = willr.scan_universe(syms_to_scan, bars_by_symbol)
    report["crossed"] = len(signals)

    if not signals:
        reasons.append("no signals crossed threshold (willr < -95)")
        return report, []

    # Rank signals by Williams %R depth (most oversold = lowest value first)
    # Guard: ensure all signals are from the same strategy
    strategies = {sig.get("strategy", "no_strategy") for sig in signals}
    if len(strategies) > 1:
        raise NotImplementedError(f"cross-strategy ranking: see V2-011 (got strategies: {strategies})")

    # Sort by willr ascending (most negative first)
    # Tie-break: alphabetical (Q-5 will fix this bias)
    ranked = sorted(signals, key=lambda sig: sig["willr"])

    # V-3: Compute features for each ranked signal
    from atlas.picker import features as features_module
    import pandas as pd
    for sig in ranked:
        symbol = sig["symbol"]
        if symbol in bars_by_symbol:
            df = bars_by_symbol[symbol]
            # Only compute features if df is a DataFrame (not test mock)
            if isinstance(df, pd.DataFrame):
                # Compute features and add to signal if any were computed
                feat = features_module.compute_features(df)
                if feat:  # Only add if features were successfully computed
                    sig["features"] = feat

    return report, ranked
