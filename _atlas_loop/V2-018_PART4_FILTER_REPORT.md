# V2-018 Part 4 — Filter Chain Attrition Report

## The Contradiction

**Previous report (documented in universe.py comments):** 501→501→494
- 501 panel
- 501 tradable_and_fractionable (all pass Alpaca filters)
- ~494 above_floors (price floor NON-BINDING, volume floor rejects ~7)

**Current report (2026-09-14 to 2026-09-16 runs):** 501→498→0
- 501 panel
- 498 tradable_and_fractionable (3 symbols rejected)
- 0 above_floors (all 498 symbols "failed" price/volume floors)

## Root Cause

The 501→498→0 attrition was NOT a filter rejection. It was a data outage:
- All 5 snapshot batches returned HTTP 404 (wrong base URL - V2-018 Part 3)
- snapshot_fetch_failed = 498 (all symbols in the tradable set)
- below_floors = 0 (no symbols fetched successfully, so none could be evaluated)
- above_floors = 0 (no symbols passed because none fetched)

This violated Rule 6: "Data outage must never be reportable as filter rejection."
V2-018 Part 2 separated these counters to distinguish fetch failures from floor rejections.

## Expected Attrition (After Part 3 Fix)

After fixing the snapshot endpoint to use data.alpaca.markets:

### Filter 1: Panel
- Input: panel_free_v1 ticker list
- Count: **501 symbols**
- Reasoning: Current S&P 500 constituents with max yfinance history (survivorship bias)

### Filter 2: Alpaca Tradable + Fractionable
- Input: 501 symbols from panel
- Expected output: **498-501 symbols** (3 may be untradable/non-fractionable)
- Reasoning: Alpaca's `/v2/assets?status=active` returns symbols with both flags
- Observed: 498 symbols pass (3 failed, but which 3 is unknown without running against live API)
- **Zero attrition would mean all 501 symbols are tradable and fractionable at Alpaca**

### Filter 3a: Price Floor ($5.00)
- Input: 498 tradable+fractionable symbols
- Threshold: price >= $5.00
- Expected output: **498 symbols** (NON-BINDING)
- Reasoning: Min observed price in panel_free_v1 = $13.89 (ticker F)
- All S&P 500 constituents trade well above $5
- **Zero attrition means threshold is inert (all symbols above floor)**
- Keep threshold: Guards against future universe expansion to penny stocks / distressed names

### Filter 3b: Volume Floor ($1M daily notional)
- Input: 498 symbols that passed price floor
- Threshold: (price × daily_volume) >= $1,000,000
- Expected output: **~491 symbols** (PARTIALLY BINDING, rejects ~7)
- Reasoning: $1M/day ≈ enough liquidity to exit $400 position without slippage
- Known rejects (from prior analysis): ERIE, ALGN, SJM, GL, AIZ, FOX, ESS
- Min observed: $530K daily notional (ERIE)
- **Non-zero attrition validates threshold is working (filters illiquid symbols)**
- Keep threshold: Ensures strategy can exit positions without moving the market

### Final Count
- above_floors: **~491 symbols** (498 - ~7 volume floor rejects)

## Reasoning for Each Floor

### Price Floor ($5.00) - KEEP (inert but protective)

**Admits:** All S&P 500 constituents (min $13.89)

**Rejects:** Penny stocks (<$5), distressed names

**Reasoning:**
- SEC classifies <$5 as "low-priced security" with higher spreads
- Mean-reversion signals less reliable in micro-caps
- At $2K account, $5 floor allows 400 shares max, reasonable granularity

**Status:** NON-BINDING on current universe, BINDING if universe expands to Russell 2000

**Decision:** KEEP. Inert threshold is acceptable - it's a guard against future universe changes, not a filter for current panel.

### Volume Floor ($1M daily notional) - KEEP (active filter)

**Admits:** Mid-to-large cap S&P 500 with deep liquidity (~494 symbols)

**Rejects:** Illiquid S&P 500 names (<$1M/day notional, ~7 symbols)

**Reasoning:**
- $1M/day ≈ $250K/hour ≈ can exit $400 position without slippage
- Lower volume means fills move the market, invalidating entry assumptions
- SPY trades $30B/day, this targets mid-tier liquidity floor

**Status:** PARTIALLY BINDING (rejects ~1.4% of panel_free_v1)

**Decision:** KEEP. Active filter removing illiquid symbols where mean-reversion execution would have slippage risk.

## Verification Steps

To verify the fix worked:

1. Run `atlas nightly --dry-run` after Part 3 fix
2. Observe filter attrition in output
3. Expected pattern: 501→498→498→~491
   - 501 panel
   - 498 tradable+fractionable (3 rejected)
   - 498 passed price floor (0 rejected - inert)
   - ~491 passed volume floor (~7 rejected - active)

4. If snapshot_fetch_failed > 0, endpoint still broken
5. If above_floors ≈ 491-494, fix succeeded

## Conclusion

The 501→498→0 pattern was a data outage (HTTP 404), not a filter rejection.
After V2-018 Part 3, the pattern should be 501→498→498→~491 with:
- Price floor: inert (zero attrition, kept as guard)
- Volume floor: active (~7 symbol attrition, removes illiquid names)

Both floors are justified and should remain.
