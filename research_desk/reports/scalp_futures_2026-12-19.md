# Intraday desk: futures re-cost and futures-native scalps, 2026-12-19

Noah, via the coordinator: a daily scalp in futures or options, and the 3 bps cost is too high for
index products. Discovery window only (2024-01..2025-06). The ETF stands in for each micro contract:
SPY = MES, QQQ = MNQ, IWM = M2K, DIA = MYM.

## Costs (round trip, bps of notional)

| Proxy | 3 bps (old) | config `FUTURES_COST_BPS` (full-size ES/NQ/RTY/YM) | micro estimate (used for the gate) |
|---|---|---|---|
| SPY / MES | 3 | 0.5 | 0.9 |
| QQQ / MNQ | 3 | 0.2 | 0.5 |
| IWM / M2K | 3 | 0.7 | 1.6 |
| DIA / MYM | 3 | 0.4 | 0.8 |

- **Why the micro column is higher.** Config's figures are for full-size contracts. A micro has
  1/10 the notional (MES $5 x 6000 = $30k, MNQ $2 x 21000 = $42k, M2K $5 x 2300 = $11.5k,
  MYM $0.5 x 44000 = $22k). Its fees are about $1.24 per round trip, and the tick is the same
  fraction of price, so: tick 0.42 / 0.12 / 0.43 / 0.23 bps plus fees 0.41 / 0.30 / 1.08 / 0.56 bps.
- **What all three columns leave out.** Slippage beyond one tick, and ETF-vs-future basis noise.

## Part 1: re-score of every earlier rule that applies to the index ETFs (57 rules)

- **Rules.** The 31 scalp tree nodes plus 26 screen rules, all restricted to SPY/QQQ/IWM/DIA rows,
  same thresholds as first run. The sector rules and the daily event screen don't apply to index ETFs.
- **Gate at each cost.** n >= 30, t_day >= 2, both halves > 0, ex-crash > 0 with t >= 2.
- **Flips** (fail at 3 bps, pass at futures cost): 0 at config cost and 0 at micro cost.
- **Expected by chance.** About 57 x 2.3% = 1.3 at the t gate alone, fewer with the other gates.
- **Full output.** `reports/scalp_futures_2026-12-19_rescore.txt`.

Reading:
- **Before cost the index ETFs show almost nothing.** Most rules sit within +-2.5 bps a trade.
  The 3 bps cost is what made them look significantly negative.
- **Best gross figures at least 600 trades deep:** S-t1000-eod +4.9, S-t1030-eod +4.5,
  GLD top-decile -> short index m30 +5.5. All are t < 1.7 at the micro cost, and their halves or
  ex-crash fail.
- **Only one clear sign: the last half-hour reverts.** Momentum from 15:30 to the close loses before
  cost (gross -2.2, t -2.23 at config cost; same for S-t1530-m15). It was seen here, not
  pre-registered, so it is a lead for a fresh-data test, not a result.

## Part 2: futures-native scalps, pre-registered 2026-12-19 before any run

- **Proxies.** SPY and QQQ (MES / MNQ); micro cost for the gate, config cost also shown.
- **Gates.** Same as part 1. A rule must also beat its control: the unconditioned rule at the same
  decision and hold.
- **Not possible on this table.** A 5-minute opening range: the first decision is 09:45, and adding
  a 09:35 decision needs a scalp.py change plus a rebuild. The ORB rules use the 15-minute range.

| # | Rule | decision | exit | side |
|---|---|---|---|---|
| O1 | Price beyond the 15-min opening range (sc_or15_break_atr != 0) | 10:00 | m30 | with the break |
| O2 | as O1 | 10:00 | close | with the break |
| O3 | as O1 | 10:00 | m30 | fade the break |
| O4 | as O1 | 10:00 | close | fade the break |
| O5 | Break in the gap's direction, \|gap\| >= its median | 10:00 | close | with the break |
| O6 | Break against the gap's direction, \|gap\| >= its median | 10:00 | close | fade (gap-fill) |
| O7 | Break after a narrow prior day (sc_prev_range_atr <= 30th pct) | 10:00 | close | with the break |
| O8 | Break after a wide prior day (>= 70th pct) | 10:00 | close | fade the break |
| V1 | \|sc_vwap_dist_atr\| >= 90th pct (10:00-15:00 decisions) | each | m30 | toward VWAP |
| V2 | \|sc_vwap_dist_atr\| >= 95th pct | each | m30 | toward VWAP |
| V3 | \|sc_vwap_dist_atr\| >= 90th pct | each | m15 | toward VWAP |
| T1 | Trend day at 15:00: \|sc_ret_open_atr\| >= 70th pct, price in the outer 20% of the range on the trend side | 15:00 | close | with the trend |
| T2 | as T1 | 15:00 | close | fade |
| R1 | Range day at 15:00: \|sc_ret_open_atr\| <= 30th pct | 15:00 | close | toward the range midpoint |
| R2 | as R1 | 15:00 | close | away from the midpoint |

Percentiles come from the SPY/QQQ rows at that decision, over the discovery window: the features'
distribution, not outcomes. VWAP reversion is scored as the return at the exit; the table holds no
path, so "touched VWAP" can't be scored.

### Part 2 results (run 2026-12-19 19:13 UTC, after the spec above)

Net bps per trade. "micro" is the gate cost; "cfg" uses config's full-size contracts.

| # | n | gross | cfg (t) | micro (t) | halves (micro) | ex-crash (t) | control |
|---|---|---|---|---|---|---|---|
| O1 break, with, m30 | 352 | +1.9 | +1.6 (0.47) | +1.2 (0.29) | 0.7 / 1.7 | +1.3 (0.41) | |
| O2 break, with, close | 352 | +4.4 | +4.0 (0.67) | +3.7 (0.60) | 0.7 / 6.2 | +2.6 (0.35) | |
| O3 break, fade, m30 | 352 | -1.9 | -2.3 | -2.6 (-1.01) | | | |
| O4 break, fade, close | 352 | -4.4 | -4.7 | -5.1 (-0.85) | | | |
| O5 break with the gap, with, close | 102 | +0.5 | +0.2 (0.63) | -0.2 (0.60) | 25.1 / -17.2 | +10.4 (1.41) | +3.7 |
| O6 break against the gap, fade, close | 82 | -28.1 | -28.4 (-2.99) | -28.7 (-3.03) | -14.2 / -38.5 | -19.4 (-2.16) | -5.1 |
| O7 break after narrow prior day, with | 105 | +7.1 | +6.8 (0.74) | +6.4 (0.69) | 7.5 / 5.8 | +0.7 (0.15) | +3.7 |
| O8 break after wide prior day, fade | 105 | +3.7 | +3.3 (0.13) | +3.0 (0.10) | 3.6 / 2.3 | -0.2 | -5.1 |
| V0 control: every row toward VWAP, m30 | 3730 | -0.3 | -0.7 | -1.0 (-1.84) | | | |
| V0b control: every row toward VWAP, m15 | 3733 | -0.8 | -1.1 | -1.5 (-3.68) | | | |
| V1 \|VWAP dist\| >= p90, m30 | 374 | -2.0 | -2.4 | -2.7 (-0.10) | -3.9 / -1.4 | -2.2 | -1.0 |
| V2 >= p95, m30 | 187 | -5.2 | -5.6 | -5.9 (-1.00) | | | -1.0 |
| V3 >= p90, m15 | 374 | -3.3 | -3.6 | -4.0 (-1.33) | | | -1.5 |
| L0 control: every day, with the move, 15:00-close | 745 | +0.1 | -0.3 | -0.6 (-0.37) | | | |
| T1 trend day, with, 15:00-close | 175 | +2.1 | +1.8 (0.10) | +1.4 (0.02) | -8.2 / 10.0 | -2.0 | -0.6 |
| T2 trend day, fade | 175 | -2.1 | -2.5 | -2.8 (-0.32) | 6.8 / -11.3 | +0.6 | +0.6 |
| R1 range day, toward midpoint | 224 | +1.3 | +1.0 (0.71) | +0.6 (0.54) | -1.7 / 3.2 | -0.7 | |
| R2 range day, away from midpoint | 224 | -1.3 | -1.7 | -2.0 (-1.20) | | | |

Pre-registered result: no rule passes. Index futures do not reward opening-range breaks or fades,
VWAP reversion (stretched prices keep going over 15-30 minutes), or trend/range-day rules in the
last hour, even at micro cost.

### Post hoc (2 looks, counted): the mirror of O6

O6 lost so strongly that its mirror, going with a break against the gap, is positive:

| Rule | n (days) | micro net | t_day | halves | ex-crash (t) |
|---|---|---|---|---|---|
| O6m, SPY/QQQ | 82 (55) | +27.4 | 2.89 | +12.9 / +37.2 | +18.0 (2.02) |
| same rule on IWM/DIA | 75 | +1.4 | 0.36 | -21.3 / +18.4 | -7.6 (-0.29) |

- **Node.** It became S-t1000-eod.3 (with the caveats in its rationale), and the tree pruned it.
  At the tree's 3 bps it has n=84, +25.6, t 2.44, but ex-crash t is 1.57, below 2.
- **Reading.** A failed gap that breaks the opening range by 10:00 runs to the close on SPY/QQQ.
  But it was found after the fact, it doesn't hold on IWM/DIA, and with about 30 looks counting
  mirrors, one pass is likely chance. Keep it as a lead only.

Scans this cycle: 57 re-scored + 15 pre-registered + 3 controls + 2 post hoc = 77 (scalp scans 58 -> 135).
