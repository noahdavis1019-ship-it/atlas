"""atlas — command line.

  atlas status              account, positions, daytrade_count, store counts (read from Alpaca now)
  atlas sync                pull orders + fills, snapshot
  atlas reconcile           sync, then compare derived state to Alpaca; exit 1 on drift
  atlas resync              rebuild the store from Alpaca (wipe recovery)
  atlas smoke [SYM] [USD]   Phase 0 proof: snapshot → buy $USD of SYM → fill → reconcile → snapshot
  atlas close SYM           exit a position (stock or option)
  atlas option SYM [USD]    enter a long call option for SYM (Phase 3)
  atlas front               the front page: completed forward trades, and the rest
  atlas ui                  start the read-only web UI on 127.0.0.1:8000
  atlas nightly             run the nightly scanner (Phase 1: willr_oversold, one position max)
  atlas schedule install    install launchd job for daily automated runs (6 PM)
  atlas schedule uninstall  uninstall launchd job
  atlas schedule status     check if launchd job is installed and loaded

Every number printed here was read from Alpaca or the store during this run.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from typing import List, Optional
from zoneinfo import ZoneInfo

from atlas import config
from atlas.data import bars
from atlas.execute.broker import AlpacaPaper, Broker
from atlas.execute import options, stocks
from atlas.measure import pnl
from atlas.record import reconcile
from atlas.record.store import Store


def _broker() -> Broker:
    return AlpacaPaper()


def _format_timestamp_et(iso_str: str) -> str:
    """Convert UTC ISO timestamp to ET display format.

    Args:
        iso_str: UTC timestamp like "2026-09-10T18:00:00Z"

    Returns:
        Formatted string like "2026-09-10 14:00:00 ET"
    """
    dt_utc = datetime.fromisoformat(iso_str.replace('Z', '+00:00'))
    dt_et = dt_utc.astimezone(ZoneInfo("America/New_York"))
    return dt_et.strftime("%Y-%m-%d %H:%M:%S ET")


def cmd_status(store: Store, broker: Broker) -> int:
    a = broker.account()
    pos = broker.positions()
    print(f"paper account   equity={a.equity:.2f} cash={a.cash:.2f} spendable={a.spendable:.2f} "
          f"multiplier={a.multiplier} daytrade_count={a.daytrade_count} options_level={a.options_trading_level}")
    print(f"positions ({len(pos)}):")
    for p in pos:
        print(f"  {p.symbol:8} qty={p.qty} avg={p.avg_entry_price} mv={p.market_value} upl={p.unrealized_pl}")
    print(f"store           {store.path}  {store.counts()}")
    return 0


def cmd_sync(store: Store, broker: Broker) -> int:
    rep = reconcile.sync(store, broker)
    print(rep.text())
    return 0 if rep.ok else 1


def cmd_reconcile(store: Store, broker: Broker) -> int:
    s = reconcile.pull_facts(store, broker)
    print(s.text())
    r = reconcile.reconcile(store, broker)
    print(r.text())
    reconcile.snapshot(store, broker)
    return 0 if r.ok else 1


def cmd_resync(store: Store, broker: Broker) -> int:
    rep = reconcile.resync(store, broker)
    print(rep.text())
    r = reconcile.reconcile(store, broker)
    print(r.text())
    return 0 if (rep.ok and r.ok) else 1


def cmd_smoke(store: Store, broker: Broker, symbol: str, notional: float) -> int:
    """Phase 0 done-criterion, as one command."""
    # J-1: CI must not place manual orders (workflow run 35771034014 placed real SPY order under mode=dry-run)
    import os
    if os.getenv("ATLAS_CI") == "1":
        print("atlas smoke refused: ATLAS_CI=1 (CI must not place manual orders)")
        return 3

    print(f"smoke: {symbol} ${notional:.2f} on {broker!r}")
    clk = broker.clock()
    if not clk.is_open:
        # Format next_open as ET
        next_open_et = clk.next_open.astimezone(ZoneInfo("America/New_York"))
        print(f"market closed (next open {next_open_et.strftime('%Y-%m-%d %H:%M ET')}); a market order would sit unfilled. Run during the session.")
        return 2
    run_id = store.start_run("smoke")
    before = reconcile.sync(store, broker)
    print(before.text())
    out = stocks.enter(store, broker, symbol, notional)
    print(out.text())
    if not out.filled:
        store.finish_run(run_id, 1, 0, 1, {"outcome": out.text()})
        return 1
    r = reconcile.reconcile(store, broker)
    print(r.text())
    after = reconcile.snapshot(store, broker)
    print(after.text())
    store.finish_run(run_id, 1, 1 if r.ok else 0, 0, {"outcome": out.text(), "reconcile": r.as_dict()})
    print("PHASE 0 " + ("PASS: order placed, fill read back, zero drift" if r.ok else "FAIL: drift after fill"))
    return 0 if r.ok else 1


def cmd_close(store: Store, broker: Broker, symbol: str) -> int:
    """Close a position - auto-detects stock vs option by symbol format."""
    reconcile.pull_facts(store, broker)

    # Check if symbol is an option contract (contains digits after letters)
    # e.g. "AAPL260117C00150000" vs "AAPL"
    is_option = any(c.isdigit() for c in symbol)

    if is_option:
        out = options.exit_position(store, broker, symbol)
    else:
        out = stocks.exit_position(store, broker, symbol)

    print(out.text())
    r = reconcile.reconcile(store, broker)
    print(r.text())
    reconcile.snapshot(store, broker)
    return 0 if (out.filled and r.ok) else 1


def cmd_option(store: Store, broker: Broker, symbol: str, budget: float) -> int:
    """Enter a long call option position (Phase 3).

    Args:
        symbol: Underlying stock ticker
        budget: Max dollars to spend on premium
    """
    print(f"option: {symbol} budget=${budget:.2f}")

    # Get current stock price from latest bar
    df = bars.get_daily_bars(symbol, lookback_days=5)
    if df.empty:
        print(f"error: no price data for {symbol}")
        return 1

    stock_price = float(df['Close'].iloc[-1])
    print(f"  stock_price={stock_price:.2f} (latest close)")

    reconcile.pull_facts(store, broker)
    out = options.enter(store, broker, symbol, stock_price, budget)
    print(out.text())

    if not out.filled:
        return 1

    r = reconcile.reconcile(store, broker)
    print(r.text())
    reconcile.snapshot(store, broker)
    return 0 if r.ok else 1


def cmd_front(store: Store, broker: Optional[Broker]) -> int:
    s = pnl.summary(store)
    print("=" * 60)
    print(f"  Completed forward trades: {s.completed_trades}")
    print("=" * 60)
    wr = "—" if s.win_rate is None else f"{100 * s.win_rate:.0f}%"
    ar = "—" if s.avg_return_pct is None else f"{s.avg_return_pct:+.2f}%"
    print(f"  win rate {wr}   avg return {ar}   total P&L {s.total_pnl:+.2f}   fees {s.total_fees:.4f}")
    if broker is not None:
        pos = broker.positions()
        print(f"  open positions: {len(pos)}" + "".join(f"  {p.symbol}({p.qty})" for p in pos))

    # Last nightly run
    # V2-017: Nightly now reconciles every run, drift surfaces here like CRASHED did
    nightly_runs = store.runs("nightly", 1)
    if nightly_runs:
        r = nightly_runs[0]
        import json
        timestamp_et = _format_timestamp_et(r["started_at"])
        if r["finished_at"] is None:
            print(f"  last nightly: CRASHED {timestamp_et}")
        else:
            d = json.loads(r["detail"])
            filled = d.get("filled", 0)
            drift = d.get("drift", 0)
            universe_empty = d.get("universe_empty", 0)
            universe_incomplete = d.get("universe_incomplete", 0)
            asset_filter_failed = d.get("asset_filter_failed")
            if drift > 0:
                # Drift detected - surface as prominently as CRASHED
                print(f"  last nightly: DRIFT={drift} {timestamp_et}  filled={filled}")
            elif universe_empty:
                # Universe empty - hard failure
                reasons = d.get("reasons", [])
                reason_str = reasons[0] if reasons else "no reason"
                print(f"  last nightly: UNIVERSE_EMPTY {timestamp_et}  ({reason_str})")
            elif universe_incomplete:
                # DD-2: Universe incomplete - partial failure (exits ran, entries refused)
                print(f"  last nightly: UNIVERSE_INCOMPLETE {timestamp_et}  ({universe_incomplete} fetch_failed)")
            elif asset_filter_failed:
                # Asset filter failed - hard failure (V2-018 Part 5)
                reasons = d.get("reasons", [])
                reason_str = reasons[0] if reasons else "no reason"
                print(f"  last nightly: ASSET_FILTER_FAILED {timestamp_et}  ({reason_str})")
            else:
                print(f"  last nightly: {timestamp_et}  filled={filled}")
    else:
        print("  last nightly: never")

    # Last reconcile
    last = store.runs("reconcile", 1)
    if last:
        r = last[0]
        import json
        d = json.loads(r["detail"])
        timestamp_et = _format_timestamp_et(r["started_at"])
        print(f"  last reconcile: {timestamp_et}  drift={len(d.get('drift', []))}")
    else:
        print("  last reconcile: never")
    return 0


def cmd_ui() -> int:
    """Start the read-only web UI."""
    from atlas.app import server
    server.serve()
    return 0


def cmd_universe(broker: Broker) -> int:
    """Load universe and print per-stage attrition. Read-only probe, no time guard.

    V2-020: The nightly --dry-run cannot answer the universe question because the
    after-hours guard returns before the universe loads. This command loads the
    universe with no time constraints and prints the filter chain attrition.

    Reports:
      panel → tradable+fractionable → snapshot_fetch_failed / below_floors → above_floors

    No store operations, no submissions, no time guard.
    """
    from atlas.picker import universe

    symbols, counts = universe.get_universe(broker)

    print(f"[universe] panel: {counts['panel']} symbols")
    print(f"[universe] tradable+fractionable: {counts['tradable_and_fractionable']} symbols")
    print(f"[universe] snapshot_fetch_failed: {counts['snapshot_fetch_failed']}, "
          f"below_floors: {counts['below_floors']}, above_floors: {counts['above_floors']}")

    # Return nonzero if universe is empty
    return 0 if counts['above_floors'] > 0 else 1


def cmd_opportunity(store: Store, since: str) -> int:
    """Compute opportunity analytics from candidate files.

    Joins candidate files against filled orders and bar data to measure:
    - Taken vs not-taken forward return at strategy hold horizon
    - Spearman rank correlation between rank and forward return
    - Count of candidates with missing forward bars

    Args:
        since: Start date (YYYY-MM-DD) for candidate window

    Returns:
        0 on success
    """
    from atlas.picker import opportunity

    result = opportunity.compute_opportunity(store, since)
    opportunity.print_opportunity_report(result)

    return 0


def cmd_scan(store: Store, broker: Broker, as_of: Optional[str] = None) -> int:
    """Run scanner only: evaluate universe, rank signals, record candidates.

    Seven-day scanning: This runs on all days (including weekends/holidays).
    It evaluates, ranks, and records candidates, but never submits orders.
    Market calendar determines whether submissions happen (via cmd_nightly).

    Args:
        store: Store instance
        broker: Broker instance
        as_of: Override session date (YYYY-MM-DD). When given, verifies market is closed
               on that date and uses it for session naming and market_closed determination.
               R-4: Allows testing Saturday scanner behavior against real universe without
               waiting for an actual weekend.

    Returns:
        0 on success (even when market is closed and no orders submitted)
        1 on failure (asset_filter_failed, universe_empty, broker_unreachable, crashed)
    """
    from atlas.picker import scan, candidates
    from atlas.execute.types import BrokerError
    from datetime import datetime

    run_id = store.start_run("scan")

    try:
        # Run scanner (no execution path)
        # X-1: Pass as_of to prevent future bar leakage
        scan_report, ranked_signals = scan.scan_and_rank(broker, as_of=as_of)
    except BrokerError as e:
        # Broker unreachable during universe fetch
        report = {
            "evaluated": 0, "crossed": 0,
            "submitted": 0,
            "reasons": [f"broker_unreachable: {e}"],
        }
        print(f"[scan] BROKER_UNREACHABLE: {e}")
        store.finish_run(run_id, attempted=0, succeeded=0, skipped=0, detail=report)
        return 1
    except Exception as e:
        # Unexpected crash
        report = {
            "evaluated": 0, "crossed": 0,
            "submitted": 0,
            "reasons": [f"crashed: {type(e).__name__}: {e}"],
        }
        print(f"[scan] CRASHED: {type(e).__name__}: {e}")
        store.finish_run(run_id, attempted=0, succeeded=0, skipped=0, detail=report)
        return 1

    # Check for hard failures (asset_filter_failed, universe_empty)
    if "asset_filter_failed" in scan_report or scan_report.get("universe_empty"):
        # Hard failure - record and exit 1
        scan_report["submitted"] = 0
        print(f"[scan] evaluated={scan_report['evaluated']} crossed={scan_report['crossed']}")
        store.finish_run(run_id, attempted=0, succeeded=0, skipped=0, detail=scan_report)
        return 1

    # R-4: --as-of override for testing scanner behavior on closed days
    # T-1: Updated to use calendar API instead of weekday check
    # Reasoning (rule 5): Allows verifying weekend/holiday scanner behavior against real universe
    # without waiting for an actual non-trading day. Refuses if date is a trading day.
    # Admits: YYYY-MM-DD dates when market is closed (weekends/holidays). Rejects: trading days, invalid dates.
    from datetime import datetime
    from zoneinfo import ZoneInfo

    if as_of:
        # Parse and validate the as-of date
        try:
            as_of_date = datetime.strptime(as_of, "%Y-%m-%d").date()
        except ValueError as e:
            print(f"[scan] ERROR: --as-of date invalid: {e}")
            return 1

        # T-1: Use calendar to verify market is closed, not weekday()
        # This correctly handles holidays (e.g. July 4th on a weekday)
        if broker.is_trading_day(as_of):
            print(f"[scan] ERROR: --as-of date {as_of} is a trading day")
            print(f"[scan] --as-of is only allowed for dates when the market is closed")
            return 1

        # Override session and market_closed
        session = as_of
        market_closed = True
        scan_report["reasons"].append(f"market_closed: --as-of override for {as_of}")
        scan_report["submitted"] = 0
    else:
        # U-4: Derive session date from broker clock, not datetime.now()
        # Reasoning: Tests set broker clock to control time; datetime.now() bypasses that control
        clk = broker.clock()
        session = clk.timestamp.astimezone(ZoneInfo("America/New_York")).date().isoformat()

        # T-1: Use calendar API instead of hours_until_open > 24 heuristic
        # Real defect: Sep 20 2026 is Sunday; heuristic fails after 09:30 ET when
        # next open is <24h away (17.4h Sunday 16:05 ET → Monday 09:30 ET)
        if not broker.is_trading_day(session):
            # Weekend or holiday - scanner ran, but no execution
            market_closed = True
            scan_report["reasons"].append(f"market_closed: {session} not a trading day per calendar")
            scan_report["submitted"] = 0
        else:
            market_closed = False

    # Record candidates (evaluated symbols NOT entered)
    # For scanner, "entered" is always empty set (scanner never executes)

    # Build evaluated list from scan results
    # S-1: reason_not_taken is written from what happened, not position in list
    # Scanner on weekend/holiday: market_closed is the reason, write all candidates
    # Scanner on trading day: atlas nightly owns candidate writing, write NO files
    if market_closed:
        evaluated_list = []
        for idx, sig in enumerate(ranked_signals):
            eval_dict = {
                "ticker": sig["symbol"],
                "strategy": sig.get("strategy", "willr_oversold"),
                "strategy_version": sig.get("strategy_version", "willr_oversold@1"),  # V-2: Version tracking
                "rank": idx + 1,
                "score": sig["willr"],
                "entry_price_ref": sig.get("close", 0.0),  # Last close from signal
                "signal_bar_date": sig["signal_bar_date"],  # U-7: Date of completed bar signal fired on
                "reason_not_taken": "market_closed"
            }
            # V-3: Add features if present in signal
            if "features" in sig and sig["features"]:
                eval_dict["features"] = sig["features"]
            evaluated_list.append(eval_dict)

        candidates_written = candidates.record_candidates(
            evaluated_list,
            entered=set(),  # Scanner never enters
            session=session
        )
        # Y-3: Show resolved absolute path, not hardcoded "candidates/"
        cand_dir = config.candidates_dir() / session
        print(f"[scan] Recorded {candidates_written} candidates to {cand_dir}/")

    # Print summary
    print(f"[scan] evaluated={scan_report['evaluated']} crossed={scan_report['crossed']} submitted=0")

    # Finish run
    scan_report["submitted"] = 0
    store.finish_run(run_id, attempted=0, succeeded=0, skipped=0, detail=scan_report)

    # Scanner success is exit 0, even when market is closed
    return 0


def _check_unpushed_commits() -> None:
    """Verify HEAD is not ahead of origin/main (T-5: unpushed commits guard).

    Fails loudly if HEAD has commits that origin/main doesn't have. This prevents
    running production code that hasn't been pushed (G-9e: cloud was 7 commits behind
    for a week because `git status --porcelain` only shows working tree, not unpushed commits).

    U-2: Guard must not fail open. Two cases:
    1. CI environment (no origin/main ref): SKIP explicitly (check is meaningless)
    2. Check failed (network, auth, timeout): REFUSE (unperformed check ≠ passed check)

    Raises:
        SystemExit: If HEAD is ahead of origin/main, or if check cannot be performed
    """
    import subprocess
    import os

    # U-2: Detect CI environment where check is meaningless
    # GitHub Actions sets GITHUB_ACTIONS=true, we also set ATLAS_CI=1
    # In CI, the checkout is detached and origin/main ref may not exist
    if os.getenv("ATLAS_CI") == "1" or os.getenv("GITHUB_ACTIONS") == "true":
        print("[nightly] Unpushed commits check skipped (CI environment)")
        return

    # First, verify we're in a git repo and origin/main ref exists
    # This distinguishes "not a git repo" from "fetch failed"
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            check=True,
            capture_output=True,
            text=True,
            timeout=5
        )
        # We're in a git repo
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        # Not a git repo, or git not installed
        print("[nightly] Unpushed commits check skipped (not a git repository)")
        return

    # Check if origin/main ref exists (before fetching)
    try:
        subprocess.run(
            ["git", "rev-parse", "--verify", "origin/main"],
            check=True,
            capture_output=True,
            text=True,
            timeout=5
        )
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        # origin/main ref doesn't exist - likely a fresh clone or detached checkout
        print("[nightly] Unpushed commits check skipped (no origin/main ref)")
        return

    # U-3: Bound the fetch with explicit timeout (see U-3 for timeout choice)
    # Timeout choice: 10 seconds (network operation during 07:00 window)
    # On timeout: REFUSE (same as if check failed)
    try:
        # Fetch origin to ensure we have latest remote state
        subprocess.run(
            ["git", "fetch", "origin", "--quiet"],
            check=True,
            capture_output=True,
            text=True,
            timeout=10  # U-3: Explicit timeout
        )
    except subprocess.TimeoutExpired:
        # U-2: Fetch timed out - check could not be performed, REFUSE
        print("\n" + "=" * 70)
        print("ERROR: UNPUSHED COMMITS CHECK FAILED")
        print("=" * 70)
        print("  git fetch origin timed out after 10 seconds")
        print()
        print("An unperformed check is not a passed check.")
        print("Cannot verify HEAD matches origin/main.")
        print()
        print("Fix:")
        print("  Check network connectivity and retry")
        print("  OR: Run in CI environment (sets ATLAS_CI=1)")
        print()
        print("Refusing to run until check can complete.")
        print("=" * 70 + "\n")
        sys.exit(3)
    except subprocess.CalledProcessError as e:
        # U-2: Fetch failed (network, auth, DNS, etc.) - check could not be performed, REFUSE
        print("\n" + "=" * 70)
        print("ERROR: UNPUSHED COMMITS CHECK FAILED")
        print("=" * 70)
        print(f"  git fetch origin failed: {e.stderr.strip() if e.stderr else str(e)}")
        print()
        print("An unperformed check is not a passed check.")
        print("Cannot verify HEAD matches origin/main.")
        print()
        print("Possible causes: network failure, auth failure, DNS timeout")
        print()
        print("Fix:")
        print("  Check network connectivity and retry")
        print("  OR: Run in CI environment (sets ATLAS_CI=1)")
        print()
        print("Refusing to run until check can complete.")
        print("=" * 70 + "\n")
        sys.exit(3)

    # Get HEAD and origin/main SHAs
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD", "origin/main"],
            check=True,
            capture_output=True,
            text=True,
            timeout=5
        )
        head_sha, origin_main_sha = result.stdout.strip().split('\n')
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        # rev-parse failed after successful fetch - should never happen, but REFUSE anyway
        print("\n" + "=" * 70)
        print("ERROR: UNPUSHED COMMITS CHECK FAILED")
        print("=" * 70)
        print(f"  git rev-parse failed: {e}")
        print()
        print("An unperformed check is not a passed check.")
        print("Refusing to run until check can complete.")
        print("=" * 70 + "\n")
        sys.exit(3)

    if head_sha == origin_main_sha:
        # HEADs match - no unpushed commits
        return

    # Check if HEAD is ahead of origin/main (has commits origin/main doesn't have)
    try:
        result = subprocess.run(
            ["git", "rev-list", "origin/main..HEAD"],
            check=True,
            capture_output=True,
            text=True,
            timeout=5
        )
        unpushed_commits = result.stdout.strip().split('\n') if result.stdout.strip() else []
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        # rev-list failed - REFUSE
        print("\n" + "=" * 70)
        print("ERROR: UNPUSHED COMMITS CHECK FAILED")
        print("=" * 70)
        print(f"  git rev-list failed: {e}")
        print()
        print("An unperformed check is not a passed check.")
        print("Refusing to run until check can complete.")
        print("=" * 70 + "\n")
        sys.exit(3)

    if unpushed_commits:
        # HEAD is ahead - FAIL LOUDLY
        print("\n" + "=" * 70)
        print("ERROR: HEAD IS AHEAD OF origin/main")
        print("=" * 70)
        print(f"  HEAD:        {head_sha[:8]}")
        print(f"  origin/main: {origin_main_sha[:8]}")
        print(f"  Unpushed commits: {len(unpushed_commits)}")
        print()
        print("This nightly run would execute code that hasn't been pushed.")
        print("The cloud would run different code than this local execution.")
        print()
        print("Fix:")
        print("  git push origin main")
        print()
        print("Refusing to run until HEAD matches origin/main.")
        print("=" * 70 + "\n")
        sys.exit(3)


def cmd_nightly(store: Store, broker: Broker, dry_run: bool = False) -> int:
    """Run the nightly scanner: load universe → scan → pick → size → submit (or dry-run)."""
    from atlas.picker import nightly
    from atlas.execute.types import BrokerError

    # T-5: Check for unpushed commits BEFORE any work (cannot be bypassed)
    # G-9e defect: 7 commits sat unpushed for a week while cloud ran old code
    # This guard fails loudly if HEAD is ahead of origin/main
    _check_unpushed_commits()

    run_id = store.start_run("nightly")

    # V2-022: Wrap nightly_scan() to split broker_unreachable from crashed
    # - BrokerError (network/DNS/connection) → broker_unreachable
    # - NotImplementedError (cross-strategy guard) → re-raise, don't swallow
    # - Other exceptions → crashed with exception type
    try:
        report = nightly.nightly_scan(store, broker, dry_run=dry_run)
    except BrokerError as e:
        # Broker unreachable - network/DNS/connection failure
        report = {
            "evaluated": 0, "crossed": 0, "passed_filters": 0, "sized": 0,
            "would_submit": 0, "submitted": 0, "submitted_pending": 0, "filled": 0, "refused": 0,
            "held": 0, "due_for_exit": 0, "exited": 0, "exit_refused": 0,
            "reasons": [f"broker_unreachable: {e}"], "drift": 0,
        }
        print(f"[nightly] BROKER_UNREACHABLE: {e}")
        # Skip reconcile - broker is unavailable
        store.finish_run(run_id, attempted=0, succeeded=0, skipped=0, detail=report)
        return 1
    except NotImplementedError:
        # Cross-strategy guard - re-raise, don't swallow
        raise
    except Exception as e:
        # Unexpected crash - logic error, bug, etc.
        report = {
            "evaluated": 0, "crossed": 0, "passed_filters": 0, "sized": 0,
            "would_submit": 0, "submitted": 0, "submitted_pending": 0, "filled": 0, "refused": 0,
            "held": 0, "due_for_exit": 0, "exited": 0, "exit_refused": 0,
            "reasons": [f"crashed: {type(e).__name__}: {e}"], "drift": 0,
        }
        print(f"[nightly] CRASHED: {type(e).__name__}: {e}")
        store.finish_run(run_id, attempted=0, succeeded=0, skipped=0, detail=report)
        return 1

    # Print report
    mode_str = " [DRY RUN]" if dry_run else ""
    # V2-013: Added exit funnel metrics
    # W-1: Added submitted_pending (accepted but not filled)
    print(f"[nightly{mode_str}] held={report['held']} due_for_exit={report['due_for_exit']} "
          f"exited={report['exited']} exit_refused={report['exit_refused']} | "
          f"evaluated={report['evaluated']} crossed={report['crossed']} "
          f"passed_filters={report['passed_filters']} sized={report['sized']} "
          f"would_submit={report.get('would_submit', 0)} submitted={report['submitted']} "
          f"submitted_pending={report['submitted_pending']} "
          f"filled={report['filled']} refused={report['refused']}")

    if report["reasons"]:
        for r in report["reasons"]:
            print(f"  reason: {r}")

    # V2-017: Reconcile EVERY run (including market_closed, dry_run, no submissions)
    # Rule 1: every run reconciles against Alpaca positions, orders, cash, and reports drift.
    # A weekend run that reconciles is how you'd learn about a fill you didn't make.
    # Drift on a scheduled run surfaces on atlas front, not as a silent log line.
    r = reconcile.reconcile(store, broker)
    print(r.text())

    # Store drift in run detail
    if r.drift:
        report["drift"] = len(r.drift)
        report["drift_detail"] = [d.as_dict() for d in r.drift]
    else:
        report["drift"] = 0

    # Finish run with drift info
    store.finish_run(
        run_id,
        attempted=report["evaluated"],
        succeeded=report["filled"],
        skipped=report["evaluated"] - report["crossed"],
        detail=report
    )

    # Return non-zero if universe_empty, universe_incomplete, asset_filter_failed, or drift detected
    # V2-018 Part 5: asset_filter_failed must surface on atlas front (nonzero exit)
    # DD-2: universe_incomplete must also surface (nonzero exit, entries refused)
    if report.get("universe_empty") or report.get("universe_incomplete") or report.get("asset_filter_failed"):
        return 1
    return 0 if r.ok else 1


def cmd_schedule_install() -> int:
    """Install launchd job for daily nightly runs."""
    from atlas import scheduler
    result = scheduler.install()
    print(result["message"])
    if "plist" in result:
        print(f"  plist: {result['plist']}")
    return 0 if result["ok"] else 1


def cmd_schedule_uninstall() -> int:
    """Uninstall launchd job."""
    from atlas import scheduler
    result = scheduler.uninstall()
    print(result["message"])
    return 0 if result["ok"] else 1


def cmd_schedule_status() -> int:
    """Check launchd job status."""
    from atlas import scheduler
    result = scheduler.status()
    print(f"Installed: {result['installed']}")
    if result["installed"]:
        print(f"Loaded: {result['loaded']}")
        if "schedule" in result:
            print(f"Schedule: {result['schedule']}")
    print(f"Message: {result['message']}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="atlas", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("status", "sync", "reconcile", "resync", "front", "ui", "universe"):
        sub.add_parser(name)
    scan_parser = sub.add_parser("scan")
    scan_parser.add_argument("--as-of", help="Override session date (YYYY-MM-DD), market must be closed")
    sm = sub.add_parser("smoke")
    sm.add_argument("symbol", nargs="?", default="SPY")
    sm.add_argument("notional", nargs="?", type=float, default=10.0)
    cl = sub.add_parser("close")
    cl.add_argument("symbol")
    opt = sub.add_parser("option")
    opt.add_argument("symbol")
    opt.add_argument("budget", nargs="?", type=float, default=500.0)
    nightly_parser = sub.add_parser("nightly")
    nightly_parser.add_argument("--dry-run", action="store_true", help="Evaluate and rank, submit nothing")

    # Opportunity subcommand
    opp = sub.add_parser("opportunity")
    opp.add_argument("--since", required=True, help="Start date (YYYY-MM-DD) for candidate window")

    # Schedule subcommand
    sched = sub.add_parser("schedule")
    sched_sub = sched.add_subparsers(dest="schedule_cmd", required=True)
    for sched_name in ("install", "uninstall", "status"):
        sched_sub.add_parser(sched_name)

    args = ap.parse_args(argv)

    try:
        if args.cmd == "ui":
            return cmd_ui()

        if args.cmd == "schedule":
            return {
                "install": lambda: cmd_schedule_install(),
                "uninstall": lambda: cmd_schedule_uninstall(),
                "status": lambda: cmd_schedule_status(),
            }[args.schedule_cmd]()

        store = Store()
        if args.cmd == "front":
            try:
                broker: Optional[Broker] = _broker()
            except config.ConfigError:
                broker = None
            return cmd_front(store, broker)
        if args.cmd == "opportunity":
            return cmd_opportunity(store, args.since)
        broker = _broker()
        return {
            "status": lambda: cmd_status(store, broker),
            "sync": lambda: cmd_sync(store, broker),
            "reconcile": lambda: cmd_reconcile(store, broker),
            "resync": lambda: cmd_resync(store, broker),
            "smoke": lambda: cmd_smoke(store, broker, args.symbol, args.notional),
            "close": lambda: cmd_close(store, broker, args.symbol),
            "option": lambda: cmd_option(store, broker, args.symbol, args.budget),
            "scan": lambda: cmd_scan(store, broker, as_of=getattr(args, 'as_of', None)),
            "nightly": lambda: cmd_nightly(store, broker, dry_run=getattr(args, 'dry_run', False)),
            "universe": lambda: cmd_universe(broker),
        }[args.cmd]()
    except config.ConfigError as e:
        print(f"config error: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
