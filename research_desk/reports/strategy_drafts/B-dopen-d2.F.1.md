# Strategy draft: B-dopen-d2.F.1, fade gap-ups at the open, hold 2 sessions

Written 2026-12-16 by the scalp lane, from `tree/bias_nodes.json` as of commit 8fda035.
**The holdout has been used.** Every validation and holdout number below is a single look.
Nothing under this node may be tuned against them, and no child of this node can be tested
on them again.

**Not an independent edge.** This is the 2-session version of the swing lane's
`B-dopen-d5.F.1` (same events, same entry, same hedge; see `B-dopen-d5.F.1.md`). The
coordinator's instruction (2026-12-16): treat it as the shorter hold of that edge, not as a
second confirmation. No children will be added under it.

## The rule in plain words

When a stock in the liquid US universe opens >= 3% above its prior close (gap-up), sell it
short at the first regular-session print and buy it back at the close 2 sessions later
(the gap day counts as session 0). The scored return is SPY-adjusted: short the stock,
long beta x SPY over the same window (beta = `pre_beta`, 120 sessions before the event,
clipped to [0, 3]), net of 10 bps.

## Numbers (SPY-adjusted, net of 10 bps)

| Window | n | mean | median | hit | t_day / days | halves (mean bps) |
|---|---|---|---|---|---|---|
| Discovery 2024-01..2025-06 | 16,504 | +53.4 | +59.2 | 0.557 | 3.23 / 374 | +52.5 / +54.4 (t_day 2.48 / 2.11) |
| Discovery without 2025-03/04 | 12,969 | +52.0 | +67.8 | 0.561 | 3.04 / 332 | |
| Validation 2025-07..12 | 6,029 | +55.7 | +87.6 | 0.558 | 1.12 / 128 | -47.8 / +163.4 |
| Holdout 2026-01.. | 19,375 | +26.2 | +46.3 | 0.532 | 1.02 / 238 | +19.8 / +32.9 |

Unhedged (short the stock alone, net): discovery +3.4 (t_day 0.13), validation +18.0
(0.33), holdout +19.6 (0.51).

Control (same window, fade every gap, both directions, same hedge): discovery +20.3,
validation +9.1, holdout +18.0 (t_day 0.88).

**What "passed" means here.** The gates out of sample are weak by design: validation needs
mean > 0 and t_day >= 1.0, and holdout needs mean > 0. This node met them, but:

- **Validation came from its second half.** The first half was -47.8; all of the edge came
  in the second half.
- **The holdout is about half the discovery mean** (+26.2 vs +53.4), with t_day 1.02. It
  beats fading every gap by only +8.2 bps.

## Parent chain

`B-dopen-d2` (all gaps, with the gap: -40.3 bps, t_day -2.27)
→ `B-dopen-d2.F` (fade all gaps: +20.3, t_day 1.14, pruned)
→ `B-dopen-d2.F.1` (gap-ups only, `gap_dir > 0`).
Sibling at a 1-day hold: `B-dopen-d1.F.1` (+40.6, t_day 1.99, pruned just under the gate).
The gap-down side, `B-dopen-d1.F.2`, is +14.5 (t_day 0.53): gap-downs barely fade.

## What the edge is made of (discovery, from the coordinator's non-gap control, 2026-12-16)

- **Gap effect, not a beta effect.** Gap-ups earn +53.4 with the hedge; the same names on
  random quiet days earn -11.9 with the same hedge. The difference is +65.3 bps
  (weekly-paired t 3.91 over 79 weeks; t_day 3.19 by the coordinator's method).
- **The stock lags a rising market; it does not fall.** Unhedged it is flat in discovery
  (+3.4). As with the d5 node, the vehicle has to be the hedged pair.
- **Shorter hold, smaller edge.** About half the d5 edge (+53 vs +104 in discovery; +26 vs
  +76 in the holdout). Holding costs (borrow) scale with days held, and the fixed costs at
  entry and exit (spread, slippage at the open) are paid in full on a smaller edge.

## Open questions for the QuantConnect backtest

- **Is d2 worth running at all next to d5?** It is the same trade, exited 3 sessions
  earlier. Use it as an exit-timing check inside the d5 backtest (exit at d2 vs d5) rather
  than as its own strategy.
- **Costs against a ~26-53 bps edge.** Borrow is small over 2 days (~0.2-0.8 bps at general
  collateral, 0.3-1%/yr x 2/252). Opening slippage is the same as d5 (estimated ~5-15 bps liquid, ~20-50
  less-liquid, see the d5 draft) and takes a larger share. The liquid half (ADV >= $100M,
  as in `8fda035`) is the only plausible version.
- **Vehicle.** A pair (short stock, long beta x SPY) only. An outright short or a put does
  not capture it, since the stock is flat unhedged.
- **Stability.** Both out-of-sample windows are weak in their first halves. Measure by
  month in the backtest and look for a regime filter (market trend), in discovery only if
  one is added to the tree.
