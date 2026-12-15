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
