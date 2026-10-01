"""Nightly runner — scan universe, pick, size, submit.

Multi-position portfolio: 5 concurrent positions, each 20% of equity.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from atlas.data import bars, sessions
from atlas.execute import stocks
from atlas.execute.broker import Broker
from atlas.execute.types import Account, AssetFilterError, BrokerError
from atlas.picker import candidates, universe, willr
from atlas.record import reconcile
from atlas.record.store import Store
from atlas import config


# V2-011a: Portfolio throughput calculation
# 5 concurrent positions with 5-session hold → ~1 entry/night → ~250 trades/year
# Per-position cap: $2000 equity / 5 = $400 (20% of equity each)
# Reasoning:
#   - 5 concurrent allows diversification across 5 independent mean-reversion signals
#   - At $2k account, $400/position keeps SEC+TAF fees < $0.01 (not the constraint)
#   - 5-session hold × 5 positions = steady-state 1 entry/night, 1 exit/night
#   - 250 trading days/year → 250 entries → genuine_exit_n: 20 reachable in ~5 weeks
#   - Admits: positions $80-$2000 (min trade $10, max 100% equity edge case)
#   - Rejects: positions >$2000 (over-leveraged) or <$10 (Alpaca min notional)
MAX_POSITION_COUNT = 5
POSITION_SIZE_PCT = 0.20  # 20% of equity per position (1 / MAX_POSITION_COUNT)

# V2-013: Exit positions after holding for max sessions (trading days, not calendar days)
# Provenance: v1 STRATEGY_MAX_HOLD_DAYS["willr_oversold"] = 5 (~/stock_screener/backend/pipeline.py)
EXIT_SESSIONS = {
    "willr_oversold": 5,  # Exit after 5 trading sessions (Mon entry → Fri is session 4, next Mon is session 5)
}

# V2-013 Part A: Lateness guard
# Cloud run fires at 07:00 ET (06:00 under EST). Laptop launchd can fire late on wake.
# Refuse entries if run starts >30 min after session open (09:30 AM).
# Reasoning: Opening auction is 9:30 AM, orders before 9:28 AM get auction fill.
# A run firing at 10:00+ AM misses auction pricing entirely - strategy sees stale prices.
# Exits may proceed regardless - closing positions uses current market price, not auction.
LATENESS_THRESHOLD_MINUTES = 30


def nightly_scan(store: Store, broker: Broker, dry_run: bool = False) -> Dict:
    """Run the nightly scan: load data → scan → pick → size → submit (or dry-run).

    Market calendar awareness:
    - If market is currently open, proceed normally (unless >30 min late)
    - If market is closed but it's a trading day: pre-open runs (< 09:28 ET) proceed,
      after-hours runs (>= 09:30 ET) are refused to prevent duplicate submissions
    - If weekend/holiday (not a trading day), skip entirely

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
            "submitted_pending": int,  # W-1: accepted but not filled (status=new)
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
        "submitted_pending": 0,  # W-1: Order accepted but not filled (status=new, awaiting auction)
        "filled": 0,
        "refused": 0,
        "held": 0,              # V2-013: open positions checked for exit
        "due_for_exit": 0,      # V2-013: positions where hold >= EXIT_SESSIONS
        "exited": 0,            # V2-013: successful exits
        "exit_refused": 0,      # V2-013: exit attempts that failed
        "scanned": False,       # R-2: Initialized to False, set to True at scan completion (line 362)
        "reasons": reasons,
    }

    # Market calendar check
    # Admissible: trading days (Mon-Fri, non-holidays) in pre-open window (< 09:28 ET)
    # Rejects: weekends, holidays, after-hours runs (>= 09:30 ET)
    # Distribution: ~252 trading days/year, ~113 non-trading days
    # Cloud run fires 07:00 ET (06:00 under EST), well within pre-open window
    clk = broker.clock()
    from datetime import datetime
    from zoneinfo import ZoneInfo

    # U-4: Derive session date from broker clock, not datetime.now()
    # T-1: Use calendar API instead of hours_until_open > 24 heuristic
    # Real defect: Sunday after 09:30 ET has next_open <24h away (fails heuristic)
    session_et = clk.timestamp.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    if not broker.is_trading_day(session_et):
        # Weekend or holiday - skip entirely
        reasons.append(f"market_closed: {session_et} not a trading day per calendar")
        return report

    if not clk.is_open:
        # Market closed but it's a trading day - check if it's an after-hours run
        # U-4: Use broker clock timestamp, not datetime.now()
        now = clk.timestamp

        # V2-013 Part A duplication guard: Refuse after-hours runs
        # Rule 5: THE PRE-OPEN WINDOW (G-3)
        # Admits: Runs from previous session close until 09:28 ET (pre-open window)
        # Rejects: Runs at/after 09:30 ET (after-hours, stale signals)
        # Reasoning: Signal uses previous session's completed bar (close price, willr).
        #   Orders submitted before 09:28 ET participate in the opening auction (Alpaca
        #   NOOP protection, see docs/alpaca-facts.md lines 87-101). Cloud run fires
        #   at 07:00 ET (06:00 under EST), well within the window.
        # Distribution: Cloud runs fire ~07:00 ET. Laptop launchd can fire late on wake
        #   (16:30, 20:00) → those are after-hours and must be refused to prevent
        #   duplicate submission when the scheduled run fires next morning.
        now_et = now.astimezone(ZoneInfo("America/New_York"))
        if now_et.hour > 9 or (now_et.hour == 9 and now_et.minute >= 30):
            # Past 09:30 ET and market is closed → after-hours run
            # This catches laptop wakes at 16:30, 20:00, etc.
            # But allows cloud run (07:00 ET) and pre-open times (< 09:28 ET)
            now_str = now_et.strftime("%Y-%m-%d %H:%M ET")
            next_open_str = clk.next_open.astimezone(ZoneInfo("America/New_York")).strftime("%Y-%m-%d %H:%M ET")
            reasons.append(f"wrong_date: after-hours run at {now_str}, next open {next_open_str} "
                          f"(cloud run fires 07:00 ET, pre-open window closes 09:28 ET)")
            report["refused"] += 1
            return report

    # V2-017: Pull latest orders and fills from broker BEFORE exit logic
    # Exit decisions read store.fills() and store.orders() to compute hold time.
    # Without this sync, exits act on stale data and reconcile only reports drift after.
    reconcile.pull_facts(store, broker)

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

            # G-2: IDEMPOTENCY FROM ALPACA - Check broker for duplicate exit this session
            # Read broker orders (rule 1: Alpaca is source of truth), not local derived position.
            # If an Atlas sell order already exists for this symbol, refuse duplicate.
            broker_orders = broker.orders(status="all", limit=500)
            atlas_sell_orders_this_symbol = [
                o for o in broker_orders
                if o.symbol == pos.symbol
                and o.side == "sell"
                and o.client_order_id.startswith("atlas-")
                and o.status not in ("canceled", "expired", "rejected")  # Terminal failures don't count
            ]

            if atlas_sell_orders_this_symbol:
                # Already submitted exit this session - refuse duplicate
                order_ids = [o.order_id for o in atlas_sell_orders_this_symbol[:3]]
                report["exit_refused"] += 1
                reasons.append(f"exit_already_submitted: {pos.symbol} has {len(atlas_sell_orders_this_symbol)} "
                              f"Atlas sell order(s): {order_ids}")
                continue  # Skip to next position

            # Exit the position (unless dry_run)
            # Rule 7: Wrap each position's exit to isolate failures - one failing symbol must not stop others
            if not dry_run:
                try:
                    exit_result = stocks.exit_position(store, broker, pos.symbol)
                    if exit_result.filled:
                        report["exited"] += 1
                    else:
                        report["exit_refused"] += 1
                        reasons.append(f"exit_refused: {pos.symbol} {exit_result.text()}")
                except BrokerError as e:
                    # Broker failure for this position - record refusal and continue to next position
                    report["exit_refused"] += 1
                    reasons.append(f"exit_refused: {pos.symbol} BrokerError: {e}")
            else:
                # Dry run: count as would-exit but don't actually exit
                reasons.append(f"would_exit: {pos.symbol} (DRY RUN)")

    # Refresh positions after exits
    current_positions = broker.positions()

    # R-1: Restore MAX_POSITION_COUNT guard (reverts erroneous 4cb71e0 removal)
    # The scan must not run when the book is full (expensive bars fetch + willr computation).
    # P-2 requirement satisfied here: report book_full condition with count of positions held.
    # No signal count available at this point (scan hasn't run), so report indicates condition only.
    if len(current_positions) >= MAX_POSITION_COUNT:
        reasons.append(f"book_full: {MAX_POSITION_COUNT} positions already held, 0 evaluated")
        report["book_full"] = 1  # Condition occurred, no signals to count (scan didn't run)
        return report

    # V2-013 Part A: Lateness guard - refuse entries if run starts >30 min after session open
    # Laptop closed → launchd fires late on wake → entries use stale prices, not opening auction.
    # Exits proceed regardless (they close positions at current market price).
    if clk.is_open:
        # Market is currently open - check if we're too late for entry
        # U-4: Use broker clock timestamp, not datetime.now()
        from zoneinfo import ZoneInfo
        now_et = clk.timestamp.astimezone(ZoneInfo("America/New_York"))

        # session_open is when market opened today (9:30 AM ET typically)
        # clk.next_open is not the right field here - we need today's open time
        # But broker.clock() doesn't provide session_open directly.
        # However, we can infer: if is_open=True and next_open is tomorrow,
        # then we can compute today's open as next_open - 1 trading day.
        # Actually, simpler: if market is open now, it opened at 9:30 AM ET today.
        # Compute today's 9:30 AM ET and compare to now.

        session_open_et = now_et.replace(hour=9, minute=30, second=0, microsecond=0)
        if now_et < session_open_et:
            # Before 9:30 AM today - market opened yesterday, impossible since is_open=True
            # This shouldn't happen, but handle gracefully
            pass
        else:
            minutes_since_open = (now_et - session_open_et).total_seconds() / 60

            if minutes_since_open > LATENESS_THRESHOLD_MINUTES:
                # Too late - refuse entries
                now_et_str = now_et.strftime("%H:%M ET")
                open_et_str = session_open_et.strftime("%H:%M ET")
                reasons.append(f"stale_open: started {now_et_str}, open was {open_et_str} "
                              f"({minutes_since_open:.0f} min late, threshold {LATENESS_THRESHOLD_MINUTES} min)")
                report["refused"] += 1
                return report

    # Load universe (V2-011a: panel_free_v1 with Alpaca filters)
    # V2-018 Part 5: Catch AssetFilterError and record in report for nonzero exit code
    try:
        syms, filter_counts = universe.get_universe(broker)
    except AssetFilterError as e:
        # Asset filter failed - set report flag and return
        reasons.append(f"asset_filter_failed: {e}")
        report["asset_filter_failed"] = str(e)
        report["evaluated"] = 0
        return report

    # V2-011a + V2-018 Part 2: Report filter step counts with separated fetch_failed and below_floor
    report["universe_panel"] = filter_counts["panel"]
    report["universe_tradable_fractionable"] = filter_counts["tradable_and_fractionable"]
    report["universe_snapshot_fetch_failed"] = filter_counts["snapshot_fetch_failed"]
    report["universe_below_floors"] = filter_counts["below_floors"]
    report["universe_above_floors"] = filter_counts["above_floors"]

    # V2-018 Part 1+2: Empty universe is a hard failure
    # Rule 6: Data outage must never be reportable as filter rejection
    # evaluated: 0 with no denominator is indistinguishable from "nothing crossed threshold"
    # Must refuse to proceed and surface the failure visibly (like CRASHED/DRIFT)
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
            # All symbols failed to fetch - data outage
            upstream = f"all {tradable} symbols failed snapshot fetch (HTTP 404 or network error)"
        elif fetch_failed > 0 and below_floors == 0:
            # Mix: some fetch failures, no floor rejections
            upstream = f"{fetch_failed}/{tradable} symbols failed snapshot fetch, 0 below floors"
        elif fetch_failed == 0 and below_floors == tradable:
            # All symbols fetched successfully but all below floors - legitimate filter rejection
            upstream = f"all {tradable} symbols below price/volume floors (no fetch failures)"
        elif fetch_failed > 0 and below_floors > 0:
            # Mix: some fetch failures, some floor rejections
            upstream = f"{fetch_failed}/{tradable} snapshot fetch failed, {below_floors} below floors"
        else:
            upstream = f"unexpected_state: fetch_failed={fetch_failed}, below_floors={below_floors}, tradable={tradable}"

        reasons.append(f"universe_empty: {upstream}")
        report["universe_empty"] = 1
        report["evaluated"] = 0
        return report

    # V2-011a: Batch fetch bars (6 requests for 501 symbols vs 501 unbatched)
    # Symbols that fail to fetch (429, errors) are omitted from bars_by_symbol.
    # Those missing symbols are fetch failures, not evaluated symbols.
    # V-1: Increased to 400 days to supply >= 260 bars for 252-bar features (atr20_pctile_252, etc.)
    bars_by_symbol = bars.get_daily_bars_batch(syms, lookback_days=400)

    # Track fetch failures: symbols in universe but not in bars_by_symbol
    fetch_failed = set(syms) - set(bars_by_symbol.keys())
    if fetch_failed:
        report["fetch_failed"] = len(fetch_failed)
        reasons.append(f"fetch_failed: {len(fetch_failed)} symbols (429 rate limit or errors)")
        # Add first few examples to reasons
        for sym in list(fetch_failed)[:5]:
            reasons.append(f"  - {sym}")

    # DD-2: Universe incomplete guard
    # Rule 5: With ~88 crossings/day on 497 symbols, a 1% gap (5 symbols) removes ~1 expected crossing.
    # More than that can change which symbol ranks first - partial universe invalidates ranking.
    # Admits: <= 5 fetch_failed (about 1% of 497, acceptable noise)
    # Rejects: > 5 fetch_failed (exits still run per rule 7, but entries refused)
    # Consequence: Universe incomplete → refuse entries, exit code 1, front page UNIVERSE_INCOMPLETE
    if len(fetch_failed) > 5:
        report["universe_incomplete"] = len(fetch_failed)
        reasons.append(f"universe_incomplete: {len(fetch_failed)} fetch_failed > 5 (entries refused, exits ran)")
        # Note: evaluated count still set below for record-keeping
        syms_to_scan = [s for s in syms if s in bars_by_symbol]
        report["evaluated"] = len(syms_to_scan)
        return report

    # Only evaluate symbols we successfully fetched bars for
    syms_to_scan = [s for s in syms if s in bars_by_symbol]
    report["evaluated"] = len(syms_to_scan)

    # Scan for signals - single strategy: willr_oversold
    signals = willr.scan_universe(syms_to_scan, bars_by_symbol)
    report["crossed"] = len(signals)
    # P-3: Mark that scan actually ran (distinguishes "scanned, found 0" from "did not scan")
    report["scanned"] = True

    if not signals:
        reasons.append("no signals crossed threshold (willr < -95)")
        return report

    # M-1: Random selection instead of willr-depth ranking
    # Measured in Forge on panel_free_v1 (1962-2015): ranking by most-negative willr
    # performed 2.11 std deviations WORSE than random (excess Sharpe vs equal-weight drift:
    # most-negative alphabetic -0.3272, uniform random -0.0994 +/- 0.1081).
    # Selection: uniform random with reproducible seeding (seed = hash of session date).
    # Guard: ensure all signals are from the same strategy
    strategies = {sig.get("strategy", "no_strategy") for sig in signals}
    if len(strategies) > 1:
        raise NotImplementedError(f"cross-strategy ranking: see V2-011 (got strategies: {strategies})")

    # Determine how many positions we can take
    # M-1: Fill up to MAX_POSITION_COUNT total positions (currently 5)
    slots_available = MAX_POSITION_COUNT - len(current_positions)

    # M-1b F-1: Seed derived from session date for reproducibility (always compute, even if book is full)
    # Process-stable hash: hash() is randomized per process by PYTHONHASHSEED, breaking reproducibility.
    # Use SHA256 for stable derivation across processes.
    import random
    import hashlib
    # session_et is YYYY-MM-DD format from line 104
    seed = int(hashlib.sha256(session_et.encode()).hexdigest()[:16], 16)

    if slots_available <= 0:
        # No slots available - all signals get reason_not_taken: book_full
        reasons.append(f"book_full: {MAX_POSITION_COUNT} positions already held")
        report["book_full"] = len(signals)
        # Will write all signals as candidates with taken: false, reason_not_taken: book_full
        picked_signals = []
    else:
        # Select up to slots_available signals using seeded random selection
        rng = random.Random(seed)

        # Shuffle signals with the seeded RNG
        shuffled = signals.copy()
        rng.shuffle(shuffled)

        # Take up to slots_available
        num_to_take = min(slots_available, len(shuffled))
        picked_signals = shuffled[:num_to_take]

        reasons.append(f"selected {num_to_take} of {len(signals)} signals via random selection (seed={seed})")

    report["taken"] = len(picked_signals)
    report["passed_filters"] = len(picked_signals)  # Keep for backward compatibility

    # Report signals that were not selected
    not_taken = len(signals) - len(picked_signals)
    if not_taken > 0:
        if slots_available <= 0:
            reasons.append(f"not_taken: {not_taken} signals (book_full)")
        else:
            reasons.append(f"not_taken: {not_taken} signals (not_selected)")

    # Record the seed in the report for candidate files (always present, even when book is full)
    report["selection_seed"] = seed

    # M-1: Size and submit each picked signal (up to slots_available)
    # V2-011a: Size at 20% of equity per position (5 concurrent positions)
    # Per-position cap = $2000 / 5 = $400
    # Admits: positions where spendable × 0.20 >= $10 (Alpaca min notional)
    # Rejects: positions < $10 (too small) or situations where 5 positions would exceed buying power
    notional = account.spendable * POSITION_SIZE_PCT
    if notional < 10.0:
        reasons.append(f"sized_notional={notional:.2f} < min_trade=10.00")
        report["refused"] += len(picked_signals)
        # Mark all picked signals as refused
        for sig in picked_signals:
            sig["_entry_refused"] = True
            sig["_refusal_reason"] = f"sized_notional={notional:.2f} < min_trade=10.00"
        # Don't return yet - still need to write candidate files
    else:
        report["sized"] = len(picked_signals)

        # H-1: SESSION-BASED ENTRY GUARD (idempotency from Alpaca)
        # Rule 5: This check admits: zero Atlas entry orders submitted this session (any status except rejected/canceled).
        # Rejects: any crossing when ANY Atlas entry order exists this session, regardless of symbol.
        # Does NOT block exits - sell orders are allowed even when entry orders exist.
        # Why read from broker: GitHub scheduler can fire late or workflow can be manually re-run on a fresh runner
        # (no local state). Reading broker.orders() makes nightly idempotent across fresh runners (rule 1: Alpaca is source of truth).
        # Define "same session": orders submitted since previous session close (16:00 ET) through now.
        # Only Atlas entry orders (client_order_id starts with "atlas-", side=buy) count - ignores manual trades and exits.

        # Calculate previous session close time (most recent 16:00 ET before now)
        from datetime import datetime, time, timedelta
        from zoneinfo import ZoneInfo
        clock = broker.clock()
        now_et = clock.timestamp.astimezone(ZoneInfo("America/New_York"))

        # If before 16:00 today, previous close was yesterday at 16:00
        # If after 16:00 today, previous close was today at 16:00
        session_close_time = time(16, 0, 0)  # 4:00 PM ET
        if now_et.time() >= session_close_time:
            # After close today - previous close is today at 16:00
            prev_close_et = now_et.replace(hour=16, minute=0, second=0, microsecond=0)
        else:
            # Before close today - previous close is yesterday at 16:00
            prev_close_et = (now_et.replace(hour=16, minute=0, second=0, microsecond=0) - timedelta(days=1))

        # Convert to UTC for comparison with order.submitted_at (which is in UTC ISO format)
        from dateutil import parser as dateparser
        prev_close_utc = prev_close_et.astimezone(ZoneInfo("UTC"))

        broker_orders = broker.orders(status="all", limit=500)
        atlas_buy_orders_this_session = [
            o for o in broker_orders
            if o.side == "buy"
            and o.client_order_id.startswith("atlas-")
            and o.status not in ("canceled", "expired", "rejected")  # Terminal failures don't count
            and dateparser.isoparse(o.submitted_at) > prev_close_utc  # Only count orders from THIS session
        ]

        if atlas_buy_orders_this_session:
            # Already entered this session (any symbol) - refuse all picks
            # This is a session-based guard, not a position limit
            existing_symbols = list({o.symbol for o in atlas_buy_orders_this_session})[:3]
            reasons.append(f"already_entered_this_session: {len(atlas_buy_orders_this_session)} Atlas entry order(s) "
                          f"exist this session, symbols: {existing_symbols}")
            report["refused"] += len(picked_signals)
            report["already_entered_this_session"] = len(picked_signals)  # S-3b: distinguishable report-level reason
            # Mark all picked signals as refused
            for sig in picked_signals:
                sig["_entry_refused"] = True
                sig["_refusal_reason"] = "already_entered_this_session"
        else:
            # Submit each picked signal (or dry-run)
            submitted_count = 0
            filled_count = 0
            pending_count = 0
            refused_count = 0

            for sig in picked_signals:
                symbol = sig["symbol"]
                if dry_run:
                    # Dry run: count what would be submitted, but don't actually submit
                    report["would_submit"] = report.get("would_submit", 0) + 1
                    reasons.append(f"would_submit: {symbol} notional=${notional:.2f} (DRY RUN)")
                    sig["_would_submit"] = True
                else:
                    # Live run: submit the order
                    # V2-013: Pass strategy to encode in client_order_id for exit logic
                    strategy_name = sig.get("strategy", "willr_oversold")  # Phase 1: only one strategy
                    result = stocks.enter(store, broker, symbol, notional, strategy=strategy_name)

                    # W-1: Distinguish pending (accepted, awaiting auction) from refused (broker rejected)
                    if result.filled:
                        submitted_count += 1
                        filled_count += 1
                        sig["_entry_filled"] = True
                    elif result.pending:
                        submitted_count += 1
                        pending_count += 1
                        reasons.append(f"submitted_pending: {symbol} {result.text()}")
                        sig["_entry_pending"] = True
                    else:
                        # Refusal: broker rejected the order
                        refused_count += 1
                        reasons.append(f"refused: {symbol} {result.text()}")
                        sig["_entry_refused"] = True
                        sig["_refusal_reason"] = result.text()

            if not dry_run:
                report["submitted"] = submitted_count
                report["filled"] = filled_count
                report["submitted_pending"] = pending_count
                # F-2: Increment refused counter (aggregates: after-hours runs, late entries, sizing failures, session guard, broker rejections)
                report["refused"] += refused_count

    # M-1: Record candidate files for all signals (taken and not taken)
    # Dry-run: writes NOTHING (no files)
    # Live run: write files with taken/reason_not_taken fields
    # Rule 7: Recorder failure must not stop the run - catch and record error
    if not dry_run:
        # Build evaluated list with ALL signals and their outcomes
        evaluated = []
        entered_symbols = set()

        # Get session date from broker clock (same logic as session_et derivation at top)
        from zoneinfo import ZoneInfo
        session_date = clk.timestamp.astimezone(ZoneInfo("America/New_York")).date().isoformat()

        # Build set of picked symbols for quick lookup
        picked_symbols = {sig["symbol"] for sig in picked_signals}

        # Process all signals (both picked and not picked)
        for rank_idx, sig in enumerate(signals, start=1):
            ticker = sig["symbol"]

            # Determine outcome for this signal
            if ticker in picked_symbols:
                # This signal was selected - check if actually entered
                if sig.get("_entry_filled") or sig.get("_entry_pending"):
                    # Successfully submitted (filled or pending)
                    was_entered = True
                    reason_not_taken = None
                    entered_symbols.add(ticker)
                elif sig.get("_entry_refused"):
                    # Broker or sizing refused
                    was_entered = False
                    reason_not_taken = "order_refused"
                elif sig.get("_would_submit"):
                    # Dry-run mode (shouldn't happen here since we check dry_run above)
                    was_entered = False
                    reason_not_taken = "would_submit"
                else:
                    # Unknown state - shouldn't happen
                    was_entered = False
                    reason_not_taken = "order_refused"
            else:
                # Signal was not selected
                if slots_available <= 0:
                    was_entered = False
                    reason_not_taken = "book_full"
                else:
                    was_entered = False
                    reason_not_taken = "not_selected"

            # Build candidate dict
            candidate_data = {
                "ticker": ticker,
                "strategy": sig["strategy"],
                "strategy_version": sig.get("strategy_version", "willr_oversold@2"),
                "rank": rank_idx,
                "score": sig["willr"],
                "entry_price_ref": sig["close"],
                "signal_bar_date": sig["signal_bar_date"],
                "selection_seed": report.get("selection_seed"),  # M-1: Include seed for reproducibility
            }

            if not was_entered:
                candidate_data["reason_not_taken"] = reason_not_taken

            evaluated.append(candidate_data)

        # Call record_candidates - catch exceptions per rule 7
        try:
            candidates.record_candidates(
                evaluated=evaluated,
                entered=entered_symbols,
                session=session_date,
                base_dir=None,  # Uses config.candidates_dir()
            )
        except Exception as e:
            # Rule 7: Recorder failure must not stop the run
            # Record failure in report and continue
            report["candidates_write_failed"] = f"{type(e).__name__}: {e}"
            reasons.append(f"candidates_write_failed: {type(e).__name__}: {e}")

    return report
