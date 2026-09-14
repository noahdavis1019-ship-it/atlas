"""Check for tied signals in nightly scan.

V2-011a Item 4: Show ranked signal list with willr values.
If multiple signals have exactly willr=-100.0, state the tie-break rule.
"""
import sys
sys.path.insert(0, '.')

from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from atlas.data import bars
from atlas.execute.broker import FakeBroker
from atlas.picker import nightly, willr, universe
from atlas.record.store import Store

# Set up test environment
store = Store(Path("/tmp/atlas_check_ties.sqlite"))
broker = FakeBroker(cash=2000.0)
broker.is_open = True

# Mock time to 09:25 AM ET
mock_time_et = datetime(2026, 9, 15, 9, 25, 0, tzinfo=ZoneInfo("America/New_York"))

# Get universe
syms, _ = universe.get_universe(broker)

# Fetch bars
bars_by_symbol = bars.get_daily_bars_batch(syms, lookback_days=365)

# Scan for signals
signals = willr.scan_universe(syms, bars_by_symbol)

print("=" * 70)
print("Signal Ranking Analysis")
print("=" * 70)
print(f"Symbols evaluated: {len(syms)}")
print(f"Signals crossed (willr < -95): {len(signals)}")
print()

if not signals:
    print("No signals found")
    sys.exit(0)

# Rank signals by Williams %R
ranked = sorted(signals, key=lambda sig: sig["willr"])

print("Ranked signals (lowest willr = most oversold):")
print()
print(f"{'Rank':<6} {'Symbol':<8} {'willr':<10} {'Notes':<30}")
print("-" * 70)

for i, sig in enumerate(ranked, 1):
    symbol = sig["symbol"]
    willr_val = sig["willr"]

    # Check for exact ties
    if i > 1 and willr_val == ranked[i-2]["willr"]:
        note = "TIE with previous"
    else:
        note = ""

    print(f"{i:<6} {symbol:<8} {willr_val:<10.2f} {note:<30}")

print()
print("=" * 70)
print("TIE-BREAKING RULE")
print("=" * 70)

# Count exact ties at willr = -100.0
exact_hundred = [s for s in ranked if abs(s["willr"] + 100.0) < 0.01]
if len(exact_hundred) > 1:
    print(f"Found {len(exact_hundred)} signals at exactly willr = -100.0:")
    for sig in exact_hundred:
        print(f"  - {sig['symbol']}")
    print()
    print("Tie-break rule (V2-011a Phase 1):")
    print("  When multiple signals have identical willr values, selection is")
    print("  DETERMINISTIC but ARBITRARY based on list order after sorting.")
    print("  Python's sorted() is stable, so ties preserve original scan order.")
    print()
    print("  Original scan order = universe.get_universe() order = panel_free_v1 order")
    print("  (alphabetical by ticker symbol)")
    print()
    print("  Consequence: Among tied signals, the alphabetically first ticker wins.")
    print("  Example: If AAPL and MSFT both have willr=-100.0, AAPL is selected.")
    print()
    print("  Future phases: Add secondary sort key (e.g., volume, gap from 200-day MA)")
elif len(exact_hundred) == 1:
    print(f"One signal at willr = -100.0: {exact_hundred[0]['symbol']}")
    print("No ties at exact -100.0")
else:
    print("No signals at exact willr = -100.0")
    print(f"Lowest willr: {ranked[0]['willr']:.2f} ({ranked[0]['symbol']})")

# Check for ties at other values
print()
print("Other ties (signals with matching willr values):")
ties_found = False
for i in range(1, len(ranked)):
    if ranked[i]["willr"] == ranked[i-1]["willr"]:
        print(f"  {ranked[i-1]['symbol']} and {ranked[i]['symbol']} both at {ranked[i]['willr']:.2f}")
        ties_found = True

if not ties_found:
    print("  None found - all signals have unique willr values")

print()
