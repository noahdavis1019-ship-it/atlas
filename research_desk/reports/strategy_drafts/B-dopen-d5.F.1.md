# Strategy draft: B-dopen-d5.F.1, fade gap-ups at the open, hold 5 sessions

Written 2026-12-15 by the swing lane, after build 49615558844 (commit 46d5f51, split-aware data).
**The holdout has been used.** Every number below from validation and holdout is a single
look; nothing under this node may be tuned against them, and no child of this node can be
tested on them again.

## The rule in plain words

When a stock in the liquid US universe opens >= 3% above its prior close (gap-up), sell it
short at the first regular-session print and buy it back at the close 5 sessions later.
The scored return is SPY-adjusted: short the stock, long beta x SPY over the same window
(beta = `pre_beta`, 120 sessions before the event, clipped to [0, 3]), net of 10 bps.

## Numbers (SPY-adjusted, net of 10 bps)

| Window | n | mean | median | hit | t_day / clusters | halves (mean bps) |
|---|---|---|---|---|---|---|
| Discovery 2024-01..2025-06 | 16,504 | +104.3 | +117.0 | 0.575 | 4.35 / 79 weeks | +99.0 / +110.1 |
| Discovery without 2025-03/04 | 12,969 | +105.2 | +128.4 | 0.578 | 3.69 / 71 | |
| Validation 2025-07..12 | 6,029 | +124.3 | +162.8 | 0.573 | 1.48 / 27 | -18.9 / +273.3 |
| Holdout 2026-01.. | 19,276 | +76.2 | +97.6 | 0.552 | 1.66 / 50 | +32.8 / +121.4 |

Control (same window, fade every gap, both directions): discovery +25.1, validation -6.2,
holdout +45.3 (t_day 2.26). The node beats the control in every window, but the control
itself is positive in the holdout, so part of the holdout edge is not specific to gap-ups.

Parent chain: `B-dopen-d5` (all gaps, with the gap: -45.1 bps, t_day -3.31) →
`B-dopen-d5.F` (fade all gaps: +25.1, t_day 1.84, pruned) → `B-dopen-d5.F.1` (gap-ups only).

## What the edge is made of (discovery only, measured 2026-12-15)

1. **The stock does not fall. It lags the market.** Short the stock alone over the same
   window: mean -11.8 bps, median -35.7, hit 0.480. Average SPY return over these
   5-day windows: +87.1 bps. Gap-ups cluster in rising markets. The "fade" is relative
   underperformance against SPY, not a price decline.
   - Short + 1x SPY: +75.3 (median +92.3, hit 0.560).
   - Short + beta x SPY (the node): +98.7 (median +113.5).
2. **It grows with beta.** Beta 0-1.2: +54.6 (1x hedge +67.1). Beta 1.2-2: +108.4
   (1x +57.1). Beta 2-3: +161.3 (1x +113.4). 8% of events sit at the beta cap of 3.
   Part of the edge may be the low-beta anomaly (high-beta names earning less than their
   beta implies), not a gap effect.
3. **It is concentrated in less-liquid names.** 20-day average volume below the median
   (2.31M shares): +153.8 (median +128.3, t_day 6.79). Above the median: +58.1
   (median +106.9, t_day 1.75). Top quartile (>= 6.0M shares): +49.8 (median +110.4,
   t_day 1.25).
4. **It is unstable through time.** The first half of validation was negative (-18.9) and
   the first half of the holdout weak (+32.8, t_day 0.55). Most of the out-of-sample edge
   came in the second halves.

## Open questions for the QuantConnect backtest

- **Vehicle.** Puts or an outright short do NOT capture this edge: unhedged, the trade is
  about flat to negative. It must be a pair: short the stock, long SPY (1x or beta-weighted).
  Test both hedge ratios. The beta-weighted hedge depends on a beta estimate that is noisy
  for small names.
- **Borrow.** Short borrow fees and locate availability are not modelled. The edge is
  largest in the less-liquid half, which is where hard-to-borrow names live. At 20-100%
  annualised borrow, 5 days costs 0.4-2%, which would erase most of that half. The backtest
  needs real borrow data, or must restrict to the liquid half.
- **Fills.** The entry is the first regular print after a gap. Model slippage and spread on
  the open for small names.
- **Position size.** Thousands of events per year (~200/week) overlap, and returns
  cluster by week. Size per event against a weekly risk budget, and cap per sector, since a
  sector gapping together is one bet.
- **Regime.** Measure the edge in down markets separately: the decomposition says it lives
  in up markets.

## Gap effect or beta effect? (discovery only, added 2026-12-15)

The clean control the coordinator asked for is **non-gap days of the same or matched names**.
I could not build it: the committed table holds only gap events (>= 3%), and this session
has no Alpaca access to fetch non-gap bars. That control has to be built on the CI side.

A weaker control the table does allow: the same trade (short the stock, long beta x SPY,
dopen to d5, net 10 bps) on **gap-downs**, matched on beta decile and liquidity half in
the same week.

- Gap-downs, short and hedged: **+31.0 bps** (n=17,173). So shorting any gapper against
  beta x SPY earns something. A part of the edge is generic to high-attention names lagging
  the market, not specific to gap-ups.
- Matched difference, gap-up minus gap-down (beta decile x liquidity x week, weighted by
  count): **+59.5 bps, t = 1.61 over 79 weeks**. That is not significant on its own.
- By beta decile (gap-up vs gap-down, bps): 0: 151/113 · 1: 56/71 · 2: 46/62 · 3: 38/107 ·
  4: 82/43 · 5: 84/26 · 6: 124/45 · 7: 94/2 · 8: 137/-93 · 9: 226/-88.
  The gap-up-specific part sits in the top beta deciles, where gap-downs bounce instead
  of lagging. In deciles 1-3, shorting gap-downs did as well as or better than shorting
  gap-ups.

Reading: at the open entry, roughly half of the +104 bps is a gapper/beta effect that
gap-downs share, and the gap-up-specific remainder (~60 bps) is not significant by itself.
Gap-downs are not a neutral control (they have their own continuation/bounce dynamics),
so this check is suggestive, not decisive. Run the non-gap control before QC.
