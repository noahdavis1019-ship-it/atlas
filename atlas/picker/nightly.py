"""Nightly runner — scan universe, pick, size, submit.

Phase 1: One position at a time (max_positions=1).
Future phases: Multi-position portfolio.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from atlas.data import bars, sessions
from atlas.execute import stocks
from atlas.execute.broker import Broker
from atlas.execute.types import Account
from atlas.picker import universe, willr
from atlas.record.store import Store


MAX_POSITION_COUNT = 1  # Phase 1-4: only one position at a time

# V2-013: Exit positions after holding for max sessions (trading days, not calendar days)
# Provenance: v1 STRATEGY_MAX_HOLD_DAYS["willr_oversold"] = 5 (~/stock_screener/backend/pipeline.py)
EXIT_SESSIONS = {
    "willr_oversold": 5,  # Exit after 5 trading sessions (Mon entry → Fri is session 4, next Mon is session 5)
}


def nightly_scan(store: Store, broker: Broker, dry_run: bool = False) -> Dict:
    """Run the nightly scan: load data → scan → pick → size → submit (or dry-run).

    Market calendar awareness:
    - If market is currently open, proceed normally (assumes running during/after hours)
    - If market is closed, check if it was open today (allows after-hours runs)
    - If weekend/holiday (next_open > 1 day away), skip entirely

    Args:
        dry_run: If True, evaluate and rank but do not submit orders

    Returns:
        Report dict with stage counts and reasons (for runs.detail)
        Format: {
            "evaluated": int,
            "crossed": int,
            "passed_filters": int,
            "sized": int,
            "would_submit": int (dry_run only),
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
        "would_submit": 0,
        "submitted": 0,
        "filled": 0,
        "refused": 0,
        "held": 0,              # V2-013: open positions checked for exit
        "due_for_exit": 0,      # V2-013: positions where hold >= EXIT_SESSIONS
        "exited": 0,            # V2-013: successful exits
        "exit_refused": 0,      # V2-013: exit attempts that failed
        "reasons": reasons,
    }

    # Market calendar check
    # Admissible: trading days (Mon-Fri, non-holidays) after 6 PM ET
    # Rejects: weekends, holidays, market closed >24h
    # Distribution: ~252 trading days/year, ~113 non-trading days
    clk = broker.clock()
    from datetime import datetime
    if not clk.is_open:
        # Market closed - check if it's a non-trading day
        # Clock.timestamp and Clock.next_open are already datetime objects (parsed in types.py)
        now = datetime.now(clk.timestamp.tzinfo)
        hours_until_open = (clk.next_open - now).total_seconds() / 3600

        if hours_until_open > 24:
            # Weekend or holiday - skip entirely
            reasons.append(f"market_closed: next open in {hours_until_open:.1f}h (weekend/holiday)")
            return report
        # Else: market closed today but was open earlier (after-hours run) - proceed

    # V2-013: Exit logic — BEFORE entry logic
    # For each open position: compute hold in trading sessions since entry fill,
    # exit any where hold >= EXIT_SESSIONS for the strategy that opened it.
    account = broker.account()
    current_positions = broker.positions()
    report["held"] = len(current_positions)

    for pos in current_positions:
        # Find entry fill to get timestamp and strategy
        fills = store.fills(pos.symbol)
        if not fills:
            reasons.append(f"exit_check: {pos.symbol} has position but no fills in store (drift)")
            continue

        # First buy fill is the entry
        entry_fill = next((f for f in fills if f["side"] == "buy"), None)
        if not entry_fill:
            reasons.append(f"exit_check: {pos.symbol} has no buy fill (options or drift)")
            continue

        # Recover opening strategy from client_order_id via order join
        order_id = entry_fill["order_id"]
        order_rows = [o for o in store.orders() if o["order_id"] == order_id]
        if not order_rows:
            reasons.append(f"exit_check: {pos.symbol} entry fill has no order record (drift)")
            continue

        client_order_id = order_rows[0]["client_order_id"]
        strategy = sessions.strategy_from_client_order_id(client_order_id)

        if not strategy:
            # Legacy order without strategy prefix - skip exit logic
            reasons.append(f"exit_check: {pos.symbol} has legacy client_order_id (no strategy prefix)")
            continue

        # Compute hold in trading sessions (bars since entry, not calendar days)
        hold = sessions.count_sessions_since(pos.symbol, entry_fill["filled_at"])
        max_hold = EXIT_SESSIONS.get(strategy)

        if max_hold is None:
            reasons.append(f"exit_check: {pos.symbol} strategy {strategy} not in EXIT_SESSIONS")
            continue

        if hold >= max_hold:
            report["due_for_exit"] += 1
            reasons.append(f"exit: {pos.symbol} hold={hold} >= {max_hold} (strategy={strategy})")

            # Exit the position (unless dry_run)
            if not dry_run:
                exit_result = stocks.exit_position(store, broker, pos.symbol)
                if exit_result.filled:
                    report["exited"] += 1
                else:
                    report["exit_refused"] += 1
                    reasons.append(f"exit_refused: {pos.symbol} {exit_result.text()}")
            else:
                # Dry run: count as would-exit but don't actually exit
                reasons.append(f"would_exit: {pos.symbol} (DRY RUN)")

    # Refresh positions after exits
    current_positions = broker.positions()

    # Check if we already have max positions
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

    # Scan for signals - single strategy: willr_oversold
    signals = willr.scan_universe(syms, bars_by_symbol)
    report["crossed"] = len(signals)

    if not signals:
        reasons.append("no signals crossed threshold (willr < -95)")
        return report

    # Rank signals by Williams %R depth (most oversold = lowest value first)
    # Single strategy only: cross-strategy ranking belongs in V2-011
    # Admissible: signals that crossed willr < -95
    # Rejects: weaker signals (less oversold)
    # Distribution: willr_oversold signals only

    # Guard: ensure all signals are from the same strategy
    strategies = {sig.get("strategy", "no_strategy") for sig in signals}
    if len(strategies) > 1:
        raise NotImplementedError(f"cross-strategy ranking: see V2-011 (got strategies: {strategies})")

    ranked = sorted(signals, key=lambda sig: sig["willr"])
    picked = ranked[0]
    report["passed_filters"] = 1

    reasons.append(f"picked {picked['symbol']} (willr={picked['willr']:.1f}, strongest of {len(signals)} signals)")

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

    # Submit (or dry-run)
    symbol = picked["symbol"]

    if dry_run:
        # Dry run: count what would be submitted, but don't actually submit
        report["would_submit"] = 1
        reasons.append(f"would_submit: {symbol} notional=${notional:.2f} (DRY RUN)")
    else:
        # Live run: submit the order
        # V2-013: Pass strategy to encode in client_order_id for exit logic
        strategy_name = picked.get("strategy", "willr_oversold")  # Phase 1: only one strategy
        result = stocks.enter(store, broker, symbol, notional, strategy=strategy_name)

        if result.filled:
            report["submitted"] = 1
            report["filled"] = 1
        else:
            report["refused"] += 1
            reasons.append(f"submit_failed: {result.text()}")

    return report
