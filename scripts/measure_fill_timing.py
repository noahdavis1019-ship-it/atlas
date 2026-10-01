"""R-3: Measure fill timing and slippage vs market open from actual Alpaca fills.

Query Alpaca for all filled buy orders, compare filled_avg_price to official
market open, report slippage in basis points.

Paper account only - no live trading.
"""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from atlas.execute.broker import AlpacaPaper
from atlas.data import bars


def main():
    """Query fills and measure slippage vs official market open."""
    broker = AlpacaPaper()

    # Get all filled buy orders
    all_orders = broker.orders(status="filled")
    buy_orders = [o for o in all_orders if o.side == "buy" and o.client_order_id.startswith("atlas-")]

    if len(buy_orders) == 0:
        print("No Atlas buy orders found in account")
        return

    print(f"Found {len(buy_orders)} Atlas buy orders (all status=filled)")

    # Filter for pre-market orders only (submitted before 09:30 ET)
    pre_market_orders = []
    for order in buy_orders:
        submitted_dt = datetime.fromisoformat(order.submitted_at.replace('Z', '+00:00'))
        submitted_et = submitted_dt.astimezone(ZoneInfo("America/New_York"))
        # Pre-market window: before 09:30 ET
        if submitted_et.hour < 9 or (submitted_et.hour == 9 and submitted_et.minute < 30):
            pre_market_orders.append(order)

    print(f"Filtered to {len(pre_market_orders)} pre-market orders (submitted before 09:30 ET)")
    print()

    # Get all fills to get filled_at timestamps
    all_fills = broker.fills()
    fills_by_order = {f.order_id: f for f in all_fills}

    # Collect fill data (use pre_market_orders only)
    results = []
    for order in pre_market_orders:
        # Parse submitted_at timestamp
        submitted_dt = datetime.fromisoformat(order.submitted_at.replace('Z', '+00:00'))
        submitted_et = submitted_dt.astimezone(ZoneInfo("America/New_York"))

        # Get fill for this order
        fill = fills_by_order.get(order.order_id)
        if not fill:
            print(f"⚠️  No fill found for order {order.order_id} ({order.symbol})")
            continue

        # Parse filled_at timestamp
        filled_dt = datetime.fromisoformat(fill.filled_at.replace('Z', '+00:00'))
        filled_et = filled_dt.astimezone(ZoneInfo("America/New_York"))

        # Get the trading day (submitted day, since launchd runs pre-market)
        session_date = submitted_et.date().isoformat()

        # Get official market open from bars
        try:
            daily_bars = bars.get_daily_bars(order.symbol, lookback_days=1)
            if daily_bars.empty:
                print(f"⚠️  No bars for {order.symbol} on {session_date}")
                continue

            # Get the bar for the session date (most recent bar)
            official_open = daily_bars.iloc[-1]["Open"]

            # Calculate slippage vs open in basis points
            filled_price = fill.price
            slippage_bps = ((filled_price - official_open) / official_open) * 10000

            results.append({
                "symbol": order.symbol,
                "submitted_at": order.submitted_at,
                "submitted_et": submitted_et.strftime("%Y-%m-%d %H:%M:%S %Z"),
                "filled_at": fill.filled_at,
                "filled_et": filled_et.strftime("%Y-%m-%d %H:%M:%S %Z"),
                "filled_avg_price": filled_price,
                "official_open": official_open,
                "slippage_bps": slippage_bps,
            })
        except Exception as e:
            print(f"⚠️  Error processing {order.symbol}: {e}")
            continue

    if len(results) == 0:
        print("No fills with available market data")
        return

    # Print table
    print(f"{'Symbol':<8} {'Submitted (ET)':<25} {'Filled (ET)':<25} {'Filled Price':<13} {'Official Open':<13} {'Slippage (bps)':<15}")
    print("-" * 125)
    for r in results:
        print(f"{r['symbol']:<8} {r['submitted_et']:<25} {r['filled_et']:<25} {r['filled_avg_price']:<13.2f} {r['official_open']:<13.2f} {r['slippage_bps']:<15.2f}")

    print()
    print(f"Total orders measured: {len(results)}")

    # Conclusion based on TIMING (filled_at), not price slippage
    print()
    if len(results) < 3:
        print(f"⚠️  Sample size too small ({len(results)} orders) - cannot conclude fill behavior from this data.")
        print("   Need at least 3 fills to assess pre-market tif=day market order execution.")
    else:
        import statistics
        slippage_values = [r['slippage_bps'] for r in results]
        n = len(slippage_values)
        mean_slippage = statistics.mean(slippage_values)
        std_dev = statistics.stdev(slippage_values) if n > 1 else 0.0
        std_error = std_dev / (n ** 0.5) if n > 1 else 0.0

        print(f"MEASUREMENT RESULT ({n} orders):")
        print(f"  n = {n}")
        print(f"  mean = {mean_slippage:.2f} bps")
        print(f"  std dev = {std_dev:.2f} bps")
        print(f"  std error = {std_error:.2f} bps")

        # Test if mean is distinguishable from zero
        if n >= 3 and std_error > 0:
            t_stat = abs(mean_slippage) / std_error
            # For small samples, use t-distribution critical values (two-tailed, 95% confidence)
            # n=3: t_crit≈4.303, n=4: t_crit≈3.182, n=5: t_crit≈2.776, n=6: t_crit≈2.571
            t_critical = {3: 4.303, 4: 3.182, 5: 2.776, 6: 2.571}.get(n, 2.447)  # n≥7: use 2.447
            if t_stat > t_critical:
                print(f"  Mean is distinguishable from zero (t={t_stat:.3f} > {t_critical:.3f})")
            else:
                print(f"  Mean is NOT distinguishable from zero (t={t_stat:.3f} < {t_critical:.3f})")

        # Check fill timing (within first minute of market open = 09:30:00 to 09:31:59)
        fills_at_open = sum(1 for r in results
                           if "09:30:" in r['filled_et'] or "09:31:" in r['filled_et'])

        print(f"  {fills_at_open}/{n} fills within first minute of market open (09:30-09:31)")

        # Count observations submitted at 07:00 ET
        fills_at_0700 = sum(1 for r in results if "07:0" in r['submitted_et'])
        print(f"  Observations submitted at 07:00 ET: {fills_at_0700}")

        if fills_at_open >= n * 0.8:  # 80%+ at opening
            print(f"  ✅ PRE-MARKET tif=day MARKET ORDERS FILL AT THE OPEN")
        else:
            print(f"  ⚠️  Only {fills_at_open}/{n} fills at market open - execution may be delayed")


if __name__ == "__main__":
    main()
