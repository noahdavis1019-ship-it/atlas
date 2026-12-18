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

QC run `research_desk/reports/qc/2026-12-16-gap_fade_pair.json` (`qc/gap_fade_pair.py`,
ENTRY=open, 20-day ADV >= $100M, raw prior close >= $5, 20 names max, 2023-12-01 to
2026-11-30). Read this run: net profit $19,669.72, fees $9,398.54, 9,051 orders, Sharpe
-0.009, drawdown 16.1%, beta -0.003.

Where the edge goes. Measured in discovery only (2024-01 to 2025-06), script
`reports/qc/2026-12-16-gap_fade_pair-discovery_diag.py` (run with `PYTHONPATH=.`). QC's window also covers validation and holdout, which the desk does not re-read.

| Question | Discovery measurement | Verdict |
|---|---|---|
| Which "liquid half"? | The +58.1 above is the share-volume median split. QC's filter, $100M dollar ADV and $5, keeps 7,535 of 16,504 gap-ups at **+83.7 net** (t_day 3.04). Unhedged: -8.9. | QC's set is better than +58, not worse |
| (1) Open print vs first minute | Daily open vs the minute table's first-minute open on 16,459 matched events: median 0.0 bps, mean +0.8, p5/p95 0.0/0.0. Entering 15 minutes later (or15) costs ~2 bps (104.8 to 102.5). | Not the leak |
| (2) 20-name cap | 5-day slots take 1,460 of 7,535 events (19%). The taken subset is not worse: alphabetical order +116.0 (t_day 2.69), random +147.3, largest gap first +139.0. Only largest-ADV first is worse: +41.5 (t_day 0.77). The algorithm takes coarse order (by Symbol, not by ADV). | Not the leak, unless coarse order tracks liquidity |
| (3) Fees | $9,398.54 / 9,051 orders = $1.04 per order, ~$4.15 per pair round trip (4 orders). On ~$2.5-3k per name (equity / 40), that is **~15 bps per trade**, against 10 bps assumed. | Real, and caused by size: $1 minimums on $2.5k tickets |

From QC's own totals: gross P&L = net profit + fees = $29,068 over ~2,263 pairs (orders / 4),
~$12.85 per pair, **~47 bps gross per trade**. Discovery gross on QC's set is +93.7 and
+126 on the capped subset. Fees therefore explain ~5 bps of the shortfall, entry ~1 bp,
and the cap none. **The rest, ~45-80 bps per trade, is not explained by anything
measurable in discovery.** Candidates that need QC's trade list, not a guess:
- The edge was smaller after discovery (all-universe holdout +76 vs discovery +104).
- LEAN fill prices at 09:31 and 15:58.
- Exit timing in `at_close`, which counts `day_i` from the entry day.
- Split and dividend handling under RAW normalization during holds.

Scale: one name is 1/40 of equity, and margin use was under 50% on 502 days. Even at the
full discovery edge, 984 trades a year x 84 bps / 40 is ~21%/yr on equity. At the measured
~32 bps net it is ~6%/yr, which is what QC shows. Ask the coordinator: the trade-level CSV
(entry/exit fill, symbol, date), to split the 45-80 bps by year and by fill vs signal price.

### QC follow-up: order list, tails and entry (2026-12-16)

The coordinator read QC's order list (`reports/qc/2026-12-16-gap_fade_pair.orders.csv.gz`):
- The entry fill was a median 33 bps below the signal (the first-minute open).
- The short leg's mean was +1 bp.
- Five squeezes cost 53-90% each (CRML, DELL, CLSK, CRWV, FCEL).

Discovery tests on QC's liquid set (n=7,535, base +83.7 net, p1 -3,585, min -17,071):
`reports/qc/2026-12-16-gap_fade_pair-tail_entry_diag.py`.
- **Gap cap: no.** Edge rises with gap size: 3-5% +65.5, 5-10% +76.9, 10-15% +146.9,
  15-25% +337.9, >25% +798.0 (n=55). Capping gaps below 15% gives +72.9, and the dropped
  213 earned +456.7. A cap removes the best trades.
- **Stop: no, in what this table can test.** The stop is checked only at the eod/d1/d2
  closes; the table has no intraday highs and no d3/d4 closes. Stop at 10/15/20/30%
  against gives +66.4/+69.0/+70.8/+70.0, all below +83.7. p1 improves only at 10-15%
  (-2,832/-3,067), and the minimum gets worse. Tails are the price of this edge; manage
  them with smaller size per name, not exits.
- **Premarket signal: yes.** Last premarket price / prior close >= 3% keeps 6,679 of
  7,530 open-gap events at +86.8 (t_day 2.98), against +83.3 for all. The 851 missed
  earned +55.5. Not testable: names that gapped >= 3% premarket but opened below 3% are
  not in the table.

Revised algorithm: `qc/gap_fade_pair_moo.py`. One change: signal at 09:28 from the
premarket price, and both legs entered market-on-open, which fills at the opening print.
No stop, no cap.

### QC MOO run, sizing, borrow and the weak quarters (2026-12-16)

**MOO run (coordinator, project 41098764, 2023-12 to 2026-11):**
- Net +48.6% (14.1%/yr), Sharpe 0.56, maxDD 12.4%, beta 0.03, fees $9,546.
- Short leg per trade: mean +51.3 bps, median +50.5.
- The fill fix recovered ~50 bps per trade.

Discovery follow-up: `reports/qc/2026-12-16-gap_fade_pair-sizing_diag.py`. All runs are at
$100k, with QC's measured fee of 15 bps at N=20 scaled by N/20, because the $1 minimum
binds on smaller tickets.

| Sizing (N names, 1/(2N) of equity each) | %/yr on equity | Weekly Sharpe | maxDD | Worst trade, % of equity |
|---|---|---|---|---|
| N=20, equal (as run) | 27.3 | 2.10 | -9.1 | -2.97 |
| N=20, vol-scaled (median ATR / ATR, clip 0.5-2) | 18.9 | 1.71 | -8.6 | -1.49 |
| N=30, equal (1/60) | 26.1 | 2.00 | -11.7 | -1.98 |
| N=30, vol-scaled | 17.1 | 1.57 | -10.3 | -0.99 |
| N=40, equal (1/80) | 25.7 | 2.18 | -9.0 | -1.49 |

Discovery is a good period, so read the table across rows, not as a level.
- **Vol-scaling: no.** It halves the worst trade but costs ~8-9 points a year and Sharpe,
  because the high-ATR names carry the edge, the same lesson as the gap cap.
- **More names: yes.** N=30-40 equal weight keeps return and Sharpe and cuts a squeeze to
  1.5-2% of equity. At $100k the fee rises with N. At larger equity it would not.
- **Borrow:** general collateral at 0.5%/yr over a 7-calendar-day hold is 0.96 bps per
  trade, which is immaterial. I found no historical hard-to-borrow list in our data, and
  did not search outside it.
- **Weak periods:** discovery by quarter (net, liquid set), with t_day and the unhedged
  short in brackets:
  - 2024Q1 +180.4 (1.55, +49.7)
  - 2024Q2 +262.9 (3.67, +127.5)
  - 2024Q3 **-73.7** (-0.75, -40.2)
  - 2024Q4 **-29.0** (-0.61, -56.2)
  - 2025Q1 +152.4 (2.08, +208.2)
  - 2025Q2 +86.5 (2.75, -149.0)
  
  The edge is lumpy: two of six discovery quarters were negative even hedged. 2025H2 is
  validation, so this lane does not read it. The cause of QC's weak 2025 is open; the
  coordinator can split QC's orders by month.

### QC N=40 run, and premarket gaps that fade before the open (2026-12-16)

N=40 (coordinator, project 41100690): net +15.2%, Sharpe -0.10, gross $36.2k vs $63.0k at
N=20. Diagnosed from QC's orders: `reports/qc/2026-12-16-gap_fade_pair_n40-orders_diag.py`.

**Where the gross went**
- Gross = stock notional x pair bps:
  - N=20: $7.43M x 85.4 bps.
  - N=40: $6.12M x 59.6 bps.
  - About $11k of the drop is notional, mostly smaller tickets compounding from a lower
    equity. About $16k is bps.
- **Exits are not it.** Exits run at 15:58 (12:58 on half days), and the median hold is
  5 sessions in both runs.
- **The trades both runs share are identical per dollar.** On the 2,190 shared pairs the
  stock leg earned 42.4 bps in both runs.
- **The 20 extra slots took weaker trades.** Their stock leg earned 6.0 bps against 42.4,
  and they made $6.01 per pair against $9.60. On discovery dates the desk table agrees
  they are weaker events (desk net +85.9 vs +114.1 on the same events). The premarket gap
  is the same size: median 4.4% vs 4.2%. Day crowding does not explain it either: in
  discovery the edge by number of gap-ups that day is not monotone (+151.8, +55.5, +96.9,
  +71.1).
- **Hedge rounding is worse on small tickets.** Achieved hedge / wanted is median 0.90 at
  N=40 vs 0.97 at N=20. 434 entries vs 98 got no SPY at all.

**The larger finding, for both N.** On discovery dates, about 41% of MOO entries
(977 of 2,398) had a premarket gap >= 3% but opened below 3% (92-96% of them):
- Those are not this node's events, and they are missing from the desk table.
- Their stock leg lost: -13.5 bps in the N=20-shared set, -33.8 in the extras.
- Entries that opened >= 3% earned +85.4 and +52.4.

This is the "not testable" caveat from the premarket-signal test above, now measured.

**Revised algorithm:** `qc/gap_fade_pair_moo_confirm.py` (N=20). One change: at 09:31,
cover today's pairs whose opening print is below 3% over the prior close. It costs about
one minute of drift and a spread on those. Freed slots are not refilled that day.
N=20 stays the reference.

### Correction: the confirm rule is dropped (2026-12-16)

The confirm variant (project 41102203) did worse than plain MOO: +26.1%, Sharpe 0.15,
gross ~$39.2k vs ~$58.1k. Check: `reports/qc/2026-12-16-gap_fade_pair_confirm-orders_diag.py`.

**My error.** The -13.5 / -33.8 bps quoted above for "opened below 3%" are the **stock leg
only**. The strategy is the pair. Held in plain MOO, with the SPY hedge, the 683 matched
covered trades earned **+28.8 bps per pair over the full period**:
- +39.0 bps through 2025-06 (n=409), with the stock leg at -17.5;
- +13.7 bps after (n=274), with the stock leg at -9.7.

These trades are weaker than the kept ones (+113.3 bps per pair) but still positive.

**The cover itself cost a median 42.3 bps** (mean 49.7): the 09:31 cover filled above
the open the rule saw.

Rule applied: the group is positive, so the confirm rule is dropped. Plain MOO at N=20 is
the reference.

### Rules for further cuts of the gap-up fade family (coordinator, 2026-12-17)

These cover the B-dclose-d2.F.1 children and any later cut of this family. Each extra
cut adds multiple-testing risk on top of an edge we already have.
- An illiquid cut (e.g. B-dclose-d2.F.1.1) cannot be traded at our size without real
  borrow data. A validation pass there is descriptive only.
- A cut counts only if it would change the QC reference. That means it must either beat
  B-dopen-d5.F.1 on pair return per signal day after costs, or add uncorrelated days.
- From the 2026-12-17 cycles on: at most one new node per cycle in this family.

### B-dopen-d5.F.1.E0 (non-earnings gaps): passes holdout, but is no better than the parent (2026-12-17)

| | Discovery | Validation | Holdout |
|---|---|---|---|
| E0 (earn_8k == 0) | +141.6, t_day 4.19 | +143.3, t_day 1.33 | +74.4, t_day 1.28, n=11,555 |
| Parent B-dopen-d5.F.1 | +104.3, t_day 4.35 | +124.3, t_day 1.48 | +76.2, t_day 1.66 |

- Dropping earnings gaps added 37 bps in discovery and 19 bps in validation, then -2 bps
  in holdout.
- E0's validation shares the parent's window, so only holdout is a clean comparison.
- The family rule's "beats d5.F.1" bar is not met out of sample, so E0 does not go to QC
  ahead of the parent. The MOO pair at N=20 stays the reference.
- I have no evidence that the earnings effect changed in 2026, and I have not looked for
  any in the holdout window.

### QC: vol-sized variant closed (2026-12-18)

`qc/gap_fade_pair_moo_volsize.py` (QC run 50170713604; result file
`reports/qc/2026-12-17-gap_fade_pair_moo_volsize.json`). Pre-registered bar: Sharpe > 0.56
with max drawdown <= 12.4%.

| Run | CAGR | Sharpe | Max DD | Fees | Beta |
|---|---|---|---|---|---|
| moo (reference, equal weight) | 14.1% | 0.56 | 12.4% | $9,546 | 0.03 |
| moo_volsize | 7.6% | 0.142 | 9.5% | $9,304 | 0.041 |

- **It misses the Sharpe bar.** The drawdown is lower, but the bar needed both.
- **This matches the discovery prior:** sizing by 1/ATR shrinks the high-ATR names that
  carry the edge.
- **Equal weight stays.** gap_fade_pair_moo is still the reference.

### B-dopen-d5.F.1.R20 (gap-up after a 20-day run-up of 7% or more): holdout pass (2026-12-18)

Against_gap, dopen to d5, net, SPY-adjusted. The unhedged short is the node_raw figure.

| | Discovery | Validation | Holdout |
|---|---|---|---|
| R20 pair | +185.2, t_day 3.88, n=5,500 | +182.6, t_day 1.20, n=2,706 | +95.9, t_day 1.38, n=5,759 |
| R20 unhedged short | +94.1, t_day 1.29 | +130.7, t_day 0.97 | +56.1, t_day 0.70 |
| Parent pair | +104.3, t_day 4.35 | +124.3, t_day 1.48 | +76.2, t_day 1.66 |
| Parent unhedged short | -3.1 | +56.8 | -1.3 |

- **QC eligibility:** holdout t_day is at least 1, so it qualifies for QC (GAMEPLAN).
- **Independence:** the validation window is shared with the parent, so validation is not
  independent. Holdout is the clean comparison.
- **What R20 adds:** +20 bps per trade in holdout over the parent, with about a third of
  the trades.
- **Vehicle:** unlike the parent, part of the edge is absolute (the unhedged short earns),
  so a put spread may capture it. The coordinator queued QC gap_fade_put_spread_r20.py.
