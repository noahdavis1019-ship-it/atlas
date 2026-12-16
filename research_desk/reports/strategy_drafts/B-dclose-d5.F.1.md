# Strategy draft: B-dclose-d5.F.1, fade gap-ups at the gap-day close, hold 5 sessions

Written 2026-12-15 by the swing lane, after build 49615558844 (commit 46d5f51, split-aware data).
**The holdout has been used.** Validation and holdout were each a single look; no child of
this node can be tested on them again.

## The rule in plain words

When a stock in the liquid US universe gaps up >= 3% at the open, sell it short at that
day's close and buy it back at the close 5 sessions later. The scored return is
SPY-adjusted (short the stock, long beta x SPY over the same window, beta = `pre_beta`
clipped to [0, 3]), net of 10 bps.

Same signal as `B-dopen-d5.F.1`, entered one session later in the day: it tests whether the
decay continues after the gap day has played out. It does, but it is smaller in every window.

## Numbers (SPY-adjusted, net of 10 bps)

| Window | n | mean | median | hit | t_day / clusters | halves (mean bps) |
|---|---|---|---|---|---|---|
| Discovery 2024-01..2025-06 | 16,504 | +85.7 | +92.5 | 0.569 | 3.95 / 79 weeks | +91.9 / +79.0 |
| Discovery without 2025-03/04 | 12,969 | +91.7 | +104.1 | 0.574 | 3.66 / 71 | |
| Validation 2025-07..12 | 6,029 | +103.9 | +123.4 | 0.568 | 1.24 / 27 | -28.3 / +241.6 |
| Holdout 2026-01.. | 19,276 | +59.1 | +69.3 | 0.541 | 1.36 / 50 | +18.8 / +101.1 |

Control (fade every gap at the close, d5): discovery +11.8, validation -21.0, holdout
+31.1 (t_day 1.73).

Parent chain: `B-dclose-d5` (all gaps, with the gap: -31.8 bps, t_day -2.02) →
`B-dclose-d5.F` (fade all: +11.8, t_day 0.75, pruned) → `B-dclose-d5.F.1` (gap-ups only).

## What the edge is made of (discovery only, measured 2026-12-15)

- **Unhedged short:** mean -81.8 bps, median -81.5, hit 0.449. The stock rises after the
  gap-day close. Average SPY over these windows: +126.8 bps.
- **Hedged:** short + 1x SPY +45.0 (median +55.1); short + beta x SPY (the node) +81.0
  (median +90.1).
- **By beta:** 0-1.2: +27.7 (1x hedge +45.4). 1.2-2: +94.1 (1x +18.7). 2-3: +154.5
  (1x +79.1). With a 1x hedge, mid-beta names add little; the beta-weighted hedge adds most.
- **By liquidity:** below-median volume +129.5 (median +101.8, t_day 6.43); above-median
  +44.9 (median +82.5, t_day 1.49); top quartile +39.5 (t_day 1.08).

## Open questions for the QuantConnect backtest

Same as `B-dopen-d5.F.1`, and this variant is weaker on every count:

- **Vehicle.** It must be hedged against SPY. Puts or an outright short lose money
  unhedged.
- **Borrow and locate.** The edge is concentrated in less-liquid, likely hard-to-borrow
  names.
- **Beta dependence.** The beta-weighted hedge is doing much of the work.
- **Unstable first halves out of sample.**

Prefer `B-dopen-d5.F.1` unless fills at the open prove too costly.

## Gap effect or beta effect? (discovery only, added 2026-12-15)

Same weaker control as `B-dopen-d5.F.1`: gap-downs with the same trade (short + beta x SPY,
dclose to d5, net 10 bps), matched on beta decile x liquidity x week. Non-gap days are not
in the committed table, so the proper control still has to be built on the CI side.

- Gap-downs, short and hedged: **+39.3 bps** (n=17,173).
- Matched gap-up minus gap-down: **+86.0 bps, t = 2.61 over 79 weeks**.
- By beta decile (gap-up vs gap-down, bps): 0: 113/75 · 1: 23/32 · 2: 31/55 · 3: 11/120 ·
  4: 53/61 · 5: 81/53 · 6: 119/81 · 7: 82/27 · 8: 122/-55 · 9: 216/-70.
  As at the open, the gap-up-specific part is concentrated in the top two beta deciles.

At the close entry the gap-up-specific part is larger and significant on this check. That
makes it the stronger candidate for "a real gap effect", even though its total edge is
smaller.

## Non-gap control: gap effect confirmed (discovery only, added 2026-12-16)

Control table: `data/daily_control_discovery.csv.gz` (build 49662883166, commit 25d12df).
For each gap-up it holds one random quiet day of the same name: |gap| < 1%, not within 5
sessions after that name's own event, same liquidity and split-aware $5 floor. Trade: short
the stock, long beta x SPY, net 10 bps. I checked the coordinator's numbers independently.
The differences match to the bp. The coordinator's levels are 10 bps higher because they
are gross of cost.

| Hold | Gap-ups (n=16,504) | Quiet days, same names (n=14,560) | Difference | Weekly-paired t (79 weeks) |
|---|---|---|---|---|
| dopen → d2 | +53.4 | -11.9 | +65.3 | 3.91 (coordinator, other method: 3.19) |
| dopen → d5 | +104.3 | -16.4 | +120.7 | 5.91 |
| dclose → d5 | +85.7 | -17.3 | +103.1 | 5.80 |
| dopen → d5, unhedged | -3.1 | -55.4 | +52.3 | 6.33 |

By beta quintile (dopen → d5, gap-up vs quiet day, bps): 101/-19 · 41/-15 · 87/-1 · 112/3 ·
181/-58. The same names on quiet days earn nothing, or lose, with the same hedge, in every
beta quintile. So this is a gap effect, not the low-beta anomaly and not a property of
which names gap. It supersedes the weaker gap-down comparison above, which mixed in
gap-downs' own dynamics.

Note: even unhedged, gap-ups beat their own quiet days by +52 bps. In a rising market the
plain short still loses money (-3.1 net), which is why the vehicle must be the hedged pair.

## Costs (estimates; none measured from our data)

| Item | Liquid half (above-median volume) | Less-liquid half |
|---|---|---|
| Edge, dopen → d5, net 10 bps | +58.1 bps (median +106.9) | +153.8 bps (median +128.3) |
| Borrow, 5 days, general collateral (~0.3-1%/yr) | ~0.5-1.5 bps | rarely available at GC |
| Borrow, 5 days, hard-to-borrow (20-100%/yr) | rare | ~40-200 bps |
| Extra slippage at the open beyond the 10 bps assumed | ~5-15 bps | ~20-50 bps |
| SPY hedge leg (round trip) | ~1 bp | ~1 bp |

Reading: the liquid half most likely survives costs, with ~35-50 bps left, mostly at GC
borrow. The less-liquid half is only worth trading where borrow is cheap and available,
and that must come from real locate data.

Put spreads do not fit this edge. The trade is a short against a long-SPY hedge, and
gap-ups lose to their quiet days even unhedged by only ~52 bps over 5 days. That is
smaller than a typical 2-4 week put spread's bid/ask plus theta on a high-IV name the day
after a gap.

**Next step (coordinator):** QuantConnect pair backtest. Short the stock, long beta x SPY,
5-day hold, liquid half first, with real borrow and fills.

## QC: +14%/yr before borrow (MOO entry); first run "not tradeable as built" (2026-12-16)

QC ran only the dopen variant (`qc/gap_fade_pair.py` ENTRY=open); this close-entry variant
was not backtested. The diagnosis is in B-dopen-d5.F.1.md: the same sizing applies (1/40 of
equity per name, $1.04 per order, ~15 bps per trade at $100k), and so does the unexplained
gap between QC's ~47 bps gross per trade and the desk's discovery number.
