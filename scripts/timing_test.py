"""V2-011a timing test: measure nightly scan end-to-end with wide universe.

Timing budget: 09:25-09:28 (3 minutes) to receive opening auction fill.
Tests three scenarios:
1. Cold cache (first run, all bars fetched)
2. Warm cache (everything cached, no fetches)
3. Realistic cache (09:25 condition - cache has T-2, need to fetch T-1 for all symbols)

Note: With FakeBroker, Alpaca API filters are skipped. Real run adds:
- /v2/assets?status=active (bulk, ~1-2s)
- /v2/assets/{symbol} × 500 (per-symbol fractionable check, ~30-60s)
- /v2/stocks/{symbol}/snapshot × 400 (price/volume check, ~20-40s)

Total API overhead estimate: ~50-100s additional on real Alpaca endpoint.
"""
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from atlas.data import bars
from atlas.execute.broker import FakeBroker
from atlas.picker import nightly
from atlas.record.store import Store


def timing_test():
    """Measure nightly scan timing with cold and warm bar caches."""
    store = Store(Path("/tmp/atlas_timing_test.sqlite"))
    broker = FakeBroker(cash=2000.0)

    # Set market open to avoid early return
    broker.is_open = True

    # Provide prices for symbols (FakeBroker needs this for universe filters to pass)
    # In test mode with no _request attr, filters are skipped and full panel is returned
    # But we need to ensure no early returns from market calendar checks

    print("=" * 70)
    print("V2-011a Timing Test: Nightly scan with wide universe")
    print("=" * 70)
    print()

    # Mock datetime.now to return 09:25 AM ET (avoids lateness guard)
    mock_time_et = datetime(2026, 9, 15, 9, 25, 0, tzinfo=ZoneInfo("America/New_York"))

    # Cold cache run (bars will be fetched from yfinance)
    print("[COLD CACHE] First run - bars fetched from yfinance...")
    print()
    with patch('datetime.datetime') as mock_dt:
        mock_dt.now.return_value = mock_time_et
        mock_dt.fromisoformat = datetime.fromisoformat
        mock_dt.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)

        start = time.time()
        report_cold = nightly.nightly_scan(store, broker, dry_run=True)
        elapsed_cold = time.time() - start

    print()
    print(f"[COLD CACHE] Elapsed: {elapsed_cold:.1f}s")
    print()

    # Warm cache run (bars should be cached)
    print("[WARM CACHE] Second run - bars from cache...")
    print()
    with patch('datetime.datetime') as mock_dt:
        mock_dt.now.return_value = mock_time_et
        mock_dt.fromisoformat = datetime.fromisoformat
        mock_dt.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)

        start = time.time()
        report_warm = nightly.nightly_scan(store, broker, dry_run=True)
        elapsed_warm = time.time() - start

    print()
    print(f"[WARM CACHE] Elapsed: {elapsed_warm:.1f}s")
    print()

    # Realistic cache run: remove most recent bar from all cached symbols,
    # then time how long it takes to fetch just yesterday's bar for each symbol
    print("[REALISTIC CACHE] Simulating 09:25 run - cache has T-2, need T-1...")
    print()

    # Remove most recent bar from all cached symbols
    modified = bars.remove_most_recent_bar_from_cache()
    print(f"[REALISTIC CACHE] Removed most recent bar from {modified} cached symbols")
    print()

    with patch('datetime.datetime') as mock_dt:
        mock_dt.now.return_value = mock_time_et
        mock_dt.fromisoformat = datetime.fromisoformat
        mock_dt.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)

        start = time.time()
        report_realistic = nightly.nightly_scan(store, broker, dry_run=True)
        elapsed_realistic = time.time() - start

    print()
    print(f"[REALISTIC CACHE] Elapsed: {elapsed_realistic:.1f}s")
    print()

    # Debug: print reasons from realistic run
    if report_realistic.get("fetch_failed"):
        print(f"Fetch failures: {report_realistic['fetch_failed']}")
        fetch_reasons = [r for r in report_realistic["reasons"] if "fetch_failed" in r]
        for r in fetch_reasons[:10]:  # First 10 lines
            print(f"  {r}")
        print()

    # Summary
    print("=" * 70)
    print("TIMING SUMMARY")
    print("=" * 70)
    print(f"Cold cache (all bars fetched):     {elapsed_cold:6.1f}s")
    print(f"Warm cache (all cached):           {elapsed_warm:6.1f}s")
    print(f"Realistic cache (fetch T-1 only):  {elapsed_realistic:6.1f}s  ← DECISION NUMBER")
    print()
    print("Budget: 09:25:00 → 09:28:00 = 180s (opening auction window)")
    print()

    if elapsed_realistic > 180:
        print(f"❌ REALISTIC CACHE FAILS TIMING BUDGET by {elapsed_realistic - 180:.1f}s")
        print("   Fix: earlier schedule (09:20) or pre-fetch bars run")
    else:
        print(f"✓ REALISTIC CACHE PASSES TIMING BUDGET with {180 - elapsed_realistic:.1f}s margin")

    print()
    print("Note: Real Alpaca API adds ~50-100s overhead for universe filters:")
    print("  - /v2/assets?status=active (bulk): ~1-2s")
    print("  - /v2/assets/{symbol} × 500 (fractionable): ~30-60s")
    print("  - /v2/stocks/{symbol}/snapshot × 400 (price/volume): ~20-40s")
    print()

    est_real_time = elapsed_realistic + 75  # Midpoint of 50-100s estimate
    if est_real_time > 180:
        print(f"❌ ESTIMATED REAL TIME: {est_real_time:.1f}s (FAILS by {est_real_time - 180:.1f}s)")
        print("   Recommended: pre-fetch run at 09:20 to build universe cache")
    else:
        print(f"✓ ESTIMATED REAL TIME: {est_real_time:.1f}s (PASSES with {180 - est_real_time:.1f}s margin)")

    print()
    print("=" * 70)
    print("UNIVERSE FILTERS (realistic cache run)")
    print("=" * 70)
    print(f"panel:          {report_realistic.get('universe_panel', 0)}")
    print(f"tradable:       {report_realistic.get('universe_tradable', 0)}")
    print(f"fractionable:   {report_realistic.get('universe_fractionable', 0)}")
    print(f"above_floors:   {report_realistic.get('universe_above_floors', 0)}")
    print()
    print("=" * 70)
    print("SIGNAL FUNNEL (realistic cache run)")
    print("=" * 70)
    print(f"evaluated:      {report_realistic.get('evaluated', 0)}")
    print(f"fetch_failed:   {report_realistic.get('fetch_failed', 0)}")
    print(f"crossed:        {report_realistic.get('crossed', 0)}")
    print(f"ranked:         {report_realistic.get('ranked', 0)}")
    print(f"taken:          {report_realistic.get('taken', 0)}")
    print(f"not_taken_rank: {report_realistic.get('not_taken_rank', 0)}")
    print(f"sized:          {report_realistic.get('sized', 0)}")
    print(f"would_submit:   {report_realistic.get('would_submit', 0)}")
    print()


if __name__ == "__main__":
    timing_test()
