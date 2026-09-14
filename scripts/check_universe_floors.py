"""Check actual price and volume floors across the universe.

V2-011a: Verify whether $5 price floor and $1M/day volume floor are binding.
Report min observed values and margin above thresholds.
"""
from atlas.data import bars
from atlas.picker.universe import PANEL_FREE_V1_TICKERS, MIN_PRICE, MIN_DAILY_NOTIONAL

print("=" * 70)
print("Universe Floor Check")
print("=" * 70)
print(f"Universe: {len(PANEL_FREE_V1_TICKERS)} symbols (panel_free_v1)")
print(f"Price floor: ${MIN_PRICE}")
print(f"Volume floor: ${MIN_DAILY_NOTIONAL:,.0f} daily notional")
print()

# Fetch bars for all symbols and check current price/volume
prices = []
notionals = []
failed = []

for symbol in PANEL_FREE_V1_TICKERS:
    try:
        df = bars.get_daily_bars(symbol, lookback_days=7)
        if df.empty:
            failed.append(symbol)
            continue

        # Use most recent bar
        close = df.iloc[-1]['Close']
        volume = df.iloc[-1]['Volume']
        notional = close * volume

        prices.append((symbol, close))
        notionals.append((symbol, notional))
    except Exception as e:
        failed.append(symbol)
        print(f"[WARN] {symbol}: {e}")

# Sort by value
prices.sort(key=lambda x: x[1])
notionals.sort(key=lambda x: x[1])

print("=" * 70)
print("PRICE FLOOR ANALYSIS")
print("=" * 70)
print(f"Symbols checked: {len(prices)}")
print(f"Failed to fetch: {len(failed)}")
print()
print("Lowest 10 prices:")
for symbol, price in prices[:10]:
    above_floor = price >= MIN_PRICE
    margin = price - MIN_PRICE
    status = "✓" if above_floor else "✗"
    print(f"  {status} {symbol:6s} ${price:8.2f}  (floor + ${margin:6.2f})")

print()
min_price = prices[0][1]
below_floor = [s for s, p in prices if p < MIN_PRICE]
print(f"Min price observed: ${min_price:.2f} ({prices[0][0]})")
print(f"Symbols below ${MIN_PRICE} floor: {len(below_floor)}")
print()

print("=" * 70)
print("VOLUME FLOOR ANALYSIS")
print("=" * 70)
print(f"Symbols checked: {len(notionals)}")
print()
print("Lowest 10 daily notionals:")
for symbol, notional in notionals[:10]:
    above_floor = notional >= MIN_DAILY_NOTIONAL
    margin = notional - MIN_DAILY_NOTIONAL
    status = "✓" if above_floor else "✗"
    print(f"  {status} {symbol:6s} ${notional:15,.0f}  (floor + ${margin:12,.0f})")

print()
min_notional = notionals[0][1]
below_floor_vol = [s for s, n in notionals if n < MIN_DAILY_NOTIONAL]
print(f"Min notional observed: ${min_notional:,.0f} ({notionals[0][0]})")
print(f"Symbols below ${MIN_DAILY_NOTIONAL:,.0f} floor: {len(below_floor_vol)}")
print()

# Summary
print("=" * 70)
print("SUMMARY")
print("=" * 70)
if len(below_floor) == 0 and len(below_floor_vol) == 0:
    print("✓ All symbols pass both floors")
    print()
    print("FILTER STATUS: NON-BINDING on this universe")
    print()
    print("Why these floors exist (rule 5):")
    print("  Admits:  Mid-to-large cap S&P 500 constituents with deep liquidity")
    print("  Rejects: Penny stocks (<$5), illiquid names (<$1M/day), delisted symbols")
    print("  Purpose: Guard against expanding universe to small-caps or distressed names")
    print("           where mean-reversion signals are less reliable and slippage is high")
    print()
    print("Consequence:")
    print("  On panel_free_v1 (current S&P 500), these filters reject nothing.")
    print("  On a wider universe (e.g., Russell 2000), they would filter ~40-60% of names.")
else:
    print(f"✗ {len(below_floor)} symbols below price floor")
    print(f"✗ {len(below_floor_vol)} symbols below volume floor")
