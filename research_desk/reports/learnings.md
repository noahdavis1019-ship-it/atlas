# What worked and what didn't

Net mean bps per trade / t (daily-clustered) / trades. Discovery 2024-01 to 2025-06, validation 2025-07 to 2025-12, holdout 2026 on; a node sees the holdout once.

## Worked (passed the untouched holdout)

| stage | node | trade | condition | discovery | validation | holdout |
|---|---|---|---|---|---|---|
| bias | B-dopen-d5.F.1.TO | against_gap dopen d5 | `(gap_dir > 0) and (pre_turnover20 >= 0.02285)` | +202.0 / 3.26 / 4096 | +184.4 / 1.26 / 2582 | +126.8 / 1.94 / 6400 |
| bias | B-dopen-d5.F.1 | against_gap dopen d5 | `gap_dir > 0` | +104.3 / 4.35 / 16504 | +124.3 / 1.48 / 6029 | +76.2 / 1.66 / 19276 |
| bias | B-dopen-d5.F.1.R20 | against_gap dopen d5 | `(gap_dir > 0) and (pre_ret20 >= 0.0701)` | +185.2 / 3.88 / 5500 | +182.6 / 1.20 / 2706 | +95.9 / 1.38 / 5759 |
| bias | B-dclose-d5.F.1 | against_gap dclose d5 | `gap_dir > 0` | +85.7 / 3.95 / 16504 | +103.9 / 1.24 / 6029 | +59.1 / 1.36 / 19276 |
| bias | B-dopen-d5.F.1.E0 | against_gap dopen d5 | `(gap_dir > 0) and (earn_8k == 0)` | +141.6 / 4.19 / 9747 | +143.3 / 1.33 / 3365 | +74.4 / 1.28 / 11555 |
| bias | B-dopen-d2.F.1 | against_gap dopen d2 | `gap_dir > 0` | +53.4 / 3.23 / 16504 | +55.7 / 1.12 / 6029 | +26.2 / 1.02 / 19375 |
| proxy | P-dopen-eod.M | with_gap dopen eod | `pre_group == 'metal'` | +7.8 / 2.05 / 748 | +12.4 / 1.59 / 256 | +6.8 / 0.73 / 482 |
| entry | F5 | against_gap open d5 | `(gap_dir > 0) and (pre_pm_vol_ratio <= 0.00548)` | +121.0 / 5.18 / 5488 | +70.1 / 1.29 / 841 | +13.4 / 0.25 / 4887 |
| bias | B-dclose-d5.1.1 | with_gap dclose d5 | `(gap_dir < 0) and (d0_ret_oc_with_gap < -0.0168)` | +109.3 / 3.03 / 5723 | +235.9 / 2.39 / 1717 | +15.7 / 0.21 / 5911 |
| bias | B-dclose-d5.1.3 | with_gap dclose d5 | `(gap_dir < 0) and (pre_avgvol20 < 1244979.4)` | +94.5 / 4.34 / 5724 | +251.3 / 2.71 / 1113 | +3.3 / 0.07 / 4325 |

## Failed (looked good in discovery, did not repeat)

| stage | node | trade | condition | discovery | validation | holdout |
|---|---|---|---|---|---|---|
| entry | PB-pm_ext.1.4.1 | with_gap pb_pm_ext eod | `(pre_pm_vol_ratio >= 0.0277) and (pre_prev_close_pos >= 0.7129)` | +85.5 / 3.78 / 109 | -4.0 / -0.08 / 21 | - |
| entry | F2.2.2 | long close d1 | `((gap_dir < 0) and (True)) and (or15_relvol_prev >= 1.6247 and or15_relvol_prev < 3.9017)` | +49.9 / 3.63 / 891 | +7.3 / 0.19 / 62 | - |
| entry | PB-pm_ext.1.4.2 | with_gap pb_pm_ext eod | `(pre_pm_vol_ratio >= 0.0277) and (or15_higher_highs_3m >= 2.0)` | +68.8 / 3.10 / 205 | -22.7 / -0.38 / 27 | - |
| entry | F3.1 | against_gap or15 d1 | `(gap_dir > 0) and (pre_prev_range_pct < 0.0232)` | +40.5 / 3.08 / 913 | +18.5 / 0.65 / 107 | - |
| bias | B-dclose-d2.F.1.2 | against_gap dclose d2 | `(gap_dir > 0) and (pre_prev_range_pct >= 0.0625)` | +77.7 / 2.85 / 5496 | +48.0 / 0.59 / 2561 | - |
| entry | F3.2 | against_gap or15 d1 | `(gap_dir > 0) and (or15_pb_gap50_dist >= 0.0327)` | +52.8 / 2.82 / 810 | +6.9 / 0.16 / 110 | - |
| bias | B-dopen-d5.F.1.H52 | against_gap dopen d5 | `(gap_dir > 0) and (((1 + gap_pct) * (1 + pre_dist_hi252) < 1) and ((1 + gap_pct) * (1 + pr` | +126.2 / 2.70 / 764 | -83.5 / -0.49 / 424 | - |
| entry | F2.2.1 | long close d1 | `((gap_dir < 0) and (True)) and (day_delta_ratio < -0.0383)` | +42.6 / 2.63 / 902 | +22.1 / 0.62 / 99 | - |
| entry | R1.1.1 | against_gap close d2 | `pre_avgvol20 < 2356216.8` | +27.8 / 2.63 / 1824 | -0.1 / -0.01 / 161 | - |
| entry | PB-vwap.1.2.1 | with_gap pb_vwap eod | `(pre_atr_pct < 0.027) and (pre_open_below_val == 1)` | +42.5 / 2.55 / 420 | -59.5 / -1.98 / 63 | - |
| entry | PB-gap50.1 | with_gap pb_gap50 eods | `or15_pb_ema9_5m_dist >= 0.0083` | +43.7 / 2.53 / 259 | -74.7 / -3.41 / 17 | - |
| bias | B-dclose-d2.F.1 | against_gap dclose d2 | `gap_dir > 0` | +34.9 / 2.44 / 16504 | +27.5 / 0.66 / 6029 | - |
| bias | B-dclose-d5.1.2 | with_gap dclose d5 | `(gap_dir < 0) and (pre_ret5 < -0.0503)` | +91.6 / 2.40 / 5729 | +251.9 / 2.63 / 1283 | -61.6 / -0.62 / 4779 |
| entry | PB-pm_ext.1.1 | with_gap pb_pm_ext eod | `pre_dist_hi252 >= -0.07` | +69.5 / 2.34 / 197 | -34.5 / 0.00 / 41 | - |
| entry | PB-pm_ext.1.4 | with_gap pb_pm_ext eod | `pre_pm_vol_ratio >= 0.0277` | +46.5 / 2.34 / 1526 | -6.8 / -0.26 / 107 | - |
| entry | F3 | against_gap or15 d1 | `gap_dir > 0` | +47.5 / 2.32 / 5726 | +10.9 / 0.50 / 698 | - |
| entry | R1.1.2 | against_gap close d2 | `or15_pb_delta_prev_dist >= 0.0618` | +52.4 / 2.32 / 1717 | -18.4 / -0.55 / 204 | - |
| bias | B-dclose-d2.F.1.3 | against_gap dclose d2 | `(gap_dir > 0) and (d0_gap_held == 0.0)` | +77.2 / 2.20 / 2954 | +73.0 / 0.95 / 1026 | - |

## Dead ends (reliable losers in discovery)

| stage | node | trade | condition | discovery | validation | holdout |
|---|---|---|---|---|---|---|
| penny | N-dopen-eod | with_gap dopen eod | `True` | -367.3 / -7.57 / 1680 | - | - |
| events | E-8k_502-eod-L | long evopen eod | `family == '8k_502'` | -31.0 / -5.88 / 5787 | - | - |
| events | E-8k_801-d10-L | long evopen d10 | `family == '8k_801'` | -104.0 / -5.70 / 7057 | - | - |
| scalp | S-t1400-m15 | with_gap t1400 m15 | `True` | -2.6 / -5.16 / 17270 | - | - |
| every | E-dclose-d1 | long dclose d1 | `True` | -10.4 / -5.06 / 185942 | - | - |
| events | E-8k_502-d10-L | long evopen d10 | `family == '8k_502'` | -87.2 / -5.03 / 5787 | - | - |
| events | E-8k_502-d1-L | long evopen d1 | `family == '8k_502'` | -38.6 / -4.70 / 5787 | - | - |
| penny | N-dclose-d1 | with_gap dclose d1 | `True` | -193.8 / -4.70 / 1680 | - | - |
| events | E-8k_101-d10-L | long evopen d10 | `family == '8k_101'` | -140.2 / -4.59 / 3503 | - | - |
| events | E-8k_502-d5-L | long evopen d5 | `family == '8k_502'` | -61.2 / -4.56 / 5787 | - | - |

## QuantConnect verdicts (strategies tested on the real vehicle)

Hand-written by the desks; the nightly learnings build appends this file unchanged. Each entry
gives the pre-registered bar, the windows, and the verdict.

### RSI(2) dip-buy on index micro futures: passes, regime-concentrated, forward test next (2026-12-18)

- **Rule (Connors).** At 15:45, if the ETF (SPY/QQQ/IWM/DIA) is above its 200-day average and
  RSI(2), with today's price as the close, is under 10, buy that index's micro future
  (MES/MNQ/M2K/MYM). The position is 0.75x the account per signal. Sell at 15:45 when the ETF is
  above its 5-day average, or after 10 sessions. Algorithm: `qc/edge_rsi2_futures.py` v2 (bdb3b53).
- **Strategy, 2022-12..2026-11** (run 50242870397):
  - CAGR 14.0%, max DD 12.0%, Sharpe 0.47, beta 0.44.
  - 166 round trips, +0.52% each, 73.5% winners.
  - By year: 2023 +1.8%, 2024 +17.0%, 2025 +8.5%, 2026 +28.8%.
  - Guards all 0 (Rolls, RollFails, NoTarget, SameDayBars).
- **Pre-registered comparison** (head of desk, before any numbers). The benchmark is
  equal-weight SPY/QQQ/IWM/DIA at a constant 0.42x (the strategy's average exposure),
  rebalanced monthly. It is an edge only if it beats the benchmark on CAGR / max DD AND on CAGR
  at matched max DD.

| Window | Strategy CAGR / DD | Benchmark 0.42x CAGR / DD | CAGR/DD (strategy vs benchmark) | Benchmark at matched DD | Verdict |
|---|---|---|---|---|---|
| 2022-12..2026-11, QC (`qc/bench_index_exposure.py`, run 50244119634) | +14.0% / 12.0% | +7.40% / 8.70% | 1.17 vs 0.85 | ~0.574x, ~+9.3% at 12.0% DD | **beats** |
| 2023-01..2025-06, desk replay on ETF closes (`reports/qc/2026-12-18-edge_rsi2_futures-vs-exposure.py`) | +10.40% / 12.16% | +7.77% / 9.07% | 0.85 vs 0.86 | 0.56x, +10.42% at 12% DD | **equal** |

- **Why it is regime-concentrated.**
  - The full-window lead comes mostly from 2026: strategy +28.8% vs benchmark +3.7%.
  - On 2023..2025H1 the strategy only matched index exposure.
  - The dip-timing edge measured on 95 trades was about +9 bps a trade over same-length drift
    (+0.37% vs +0.28%).
  - The 4-year window is also the one the rule was chosen on, so this is not out of sample.
- **What it is.** Leveraged long-index exposure entered on dips. In 2026 the dip timing added a
  lot. Before 2026 it added about nothing.
- **Next.** Forward test (paper, through Atlas, only on Noah's say-so). Compare it against the
  0.42x benchmark from the same start date.
- **Closed at this rule.** Metals: `qc/edge_rsi2_metals.py` v2 made CAGR 0.6% with DD 22.2%,
  failing the bar.

### Intraday desk: 15–60 minute timing families closed at 44 scans (2026-12-18)

- **What was screened.** Discovery data (2024-01..2025-06) on the scalp table, cost 3 bps, every
  bar set before the run. Tables are in `reports/scalp_screen_2026-12-18.md`. The families:
  - flush-buying (liquidity provision)
  - SPY/QQQ lead-lag
  - prior-day high/low sweeps
  - two-day gap runs
  - first hour → rest of day
  - TLT/GLD/USO → SPY
  - first half-hour → last half-hour momentum (Gao-Han-Li-Zhou)
  - sector laggard catch-up, spillover and pair reversion
  - lunch-range breakouts
- **Verdict.** Nothing reaches the gate. The real effects are about 1–5 bps before cost, the size
  of the cost itself: cross-asset tells, afternoon reversion and laggards that keep lagging.
  Large "edges" came only from the 2025-03/04 crash, such as buying flushes on news volume.
- **Closed.** Timing alone does not pay on these liquid names at 15–60 minute holds. The desk
  moves to event-conditioned intraday trades with longer holds.

### Event desk: offering short is real but not tradeable by Noah (2026-12-18)

- **What was screened.** The events stage (SEC filings, `catalysts/ev_*.csv`), discovery data
  (2024-01..2025-06), entry at the first open after the filing is public, SPY-adjusted, 10 bps
  cost. The data guard from 09c837a is applied: $5 floor, 3x prior-close jump, ±10-session
  split window.
- **Finding.** Shorting a stock the session after it prices a 424B1/B4/B5 offering, held 2
  days, is strong.
  - `E-offering-d2-S.1`, issuer more than 50% below its 52-week high: n=680, +409 bps, median
    +419, t_day 5.86, ex-crash t_day 5.26.
  - `.2`, opens down at least 0.5%, and `.3`, below its EMA50: about +190–230 bps,
    t_day around 5.
- **Tradeability.** The edge lives in sub-$10 / illiquid names, which are hard to borrow and
  have no usable options. On price >= $10 and ADV20 >= $20M:
  - The root is n=1,376, +54 bps, median +20, t_day 2.53.
  - `.2` is +97 bps, median +19, t_day 2.00.
  - `.3` is +27 bps, t_day 1.05.
  - `.1` has n=84 (too few to judge).
- **Verdict: real, not tradeable by Noah.** A 2-day put hold would not clear the option spread
  on a +20 bps median. No liquid child was added: it would be a cut chosen after looking. The
  small-cap children are not sent to validation, to save the window.

### Event desk: officer-change short is real against the control, but too thin for options (2026-12-18)

- **Node.** `E-8k_502-d1-S.1`: short the day after an 8-K Item 5.02 (officer or director
  change) at a stock with pre_beta >= 1.3.
- **Liquid names** (price >= $10, ADV20 >= $20M): n=1,349, +53 bps, median +48, t_day 3.86,
  ex-crash t_day 3.98.
- **Matched control.** Random sessions with the same filter (daily_control, liquid, beta >= 1.3,
  short d1) give -8 bps, t_day -0.81. So the filing adds about 60 bps.
- **Verdict.** Real against the control, but too thin for options: +53 bps over 1 day cannot
  carry a put spread, and Noah does not short shares. No validation spent.
- **Desk standard from now on.** Every events node is measured against the random-session
  control with the same filters, not against zero.

### Event desk: liquid names drift down after any SEC filing (2026-12-18)

- **What.** Across every filing family (8-K 1.01, 5.02 and 8.01, offerings, 13D, NT; not
  Form 4 buys), liquid names (>= $10, ADV20 >= $20M) underperform beta x SPY after the filing.
- **Size.** The all-family liquid long is -42 bps at d1 and -73 bps at d5. The random-session
  control is -13 and -16 bps.
- **Shape.** About -30 to -50 bps at d1 and about -100 bps at d10 per 8-K family. The drop grows
  with the hold.
- **Use.** A family-level events short mostly harvests this generic post-filing drift. Judge an
  events node against its own family baseline or the control. No long-side event effect was
  found in liquid names, so calls are not a vehicle here.

### Options on the gap-up fade: closed for good (F.1, R20, TO) (2026-12-18)

| Test (QC, 2022-12..2026-11) | Vehicle | Result | Audit |
|---|---|---|---|
| gap_fade_put_spread (F.1, all gap-ups) | buy put spreads | -95% | the unhedged fade is ~0 bps; buying premium paid ~11% of premium a trade |
| gap_fade_call_credit (F.1) | sell bear call spreads | 2024+ mechanics broken; clean 2023: option cash -$51k (-22% of risk a spread) | `reports/qc/2026-12-18-gap_fade_call_credit-orders_audit.py` |
| gap_fade_call_credit_r20 (R20, fixed mechanics) | sell bear call spreads | -31.7%/yr, every year negative | all 2,774 orders filled, no assignments |
| gap_fade_putspread_to (TO, pre-registered) | ATM/-5% put debit spread, 7-16 DTE | -92.7%; clean spreads -42.6% of debit, 27% winners, negative every year | `reports/qc/2026-12-18-gap_fade_putspread_to-orders_audit.py` |

- **Desk-wide lesson: an edge that lives in names with wide or missing options cannot be moved
  to options.**
  - In the TO test, the names QC could trade (a listed 7-16 DTE expiry, both legs within 15% of
    mid) faded -48.2 bps unhedged on the desk table (n=138).
  - The TO names it could not trade faded +210.1 bps (n=1,570).
  - The options filter selected exactly the names that do not fade. QC's own signal diagnostic
    agrees: +0.58% across all signals vs the desk's +1.3%.
- **Rule from now on (head of desk):** every stock-level idea meant for Noah is first measured
  on the subset with tight weekly options, before any QC vehicle test.
- **What stays open:** the gap-up fade as a hedged stock pair (gap_fade_pair_moo, the stock-side
  QC reference) is unaffected.

## 2026-12-18 — Event desk options tests 1 and 2 (pre-registered, QC quote chains): both fail

Pre-registration: reports/strategy_drafts/EV-options-preregistration.md. Bar: n>=80, mean>0, t>=2, holds ex-crash and in both halves, beats its own control by t>=2. Fills: mid +/- 25% of spread, $0.65/contract, returns on max risk. Source files: reports/qc/2026-12-18-ev_earnings_iv.json, reports/qc/2026-12-18-ev_index_events.json.

**Test 1: earnings implied move vs the name's last 8 moves.** 169 liquid names, 806 events measured, discovery window.
- The iron condor loses. IC.all: n=255, mean -9.2%, t_wk -2.85. IC.rich (the tested cell): n=79, mean -13.0%, t -2.14. A rich implied move does not make the condor pay.
- The calendar loses. CAL.all: n=705, mean -21.1%, t -9.26.
- The cheap straddle is the closest cell. STR.cheap: n=59, mean +36.7%, median -0.2%, t 1.60, t_vs_all 1.80. That is below the n and t bars, and the median is zero, so it fails. It is not carried forward without a fresh pre-registration.
- The pre-2023 check is thin (IC n=22). 715 events were skipped for want of 8 prior earnings moves.

**Test 2: SPY/QQQ macro releases.**
- Overnight short iron fly (all releases pooled): FLY.ovn.rel n=90, mean -0.2%, t -0.02. Fail.
- PCE alone: n=30 over 17 days, +13.7%, t 1.51, t_vs_ctl 2.00. This is one cell of 13 and underpowered, so it fails.
- FOMC intraday fly: n=21 over 12 days, +15.7%, t 1.44. Fail on n.
- Control fact, not tested: the long 0DTE straddle on ordinary afternoons loses (STR.intra.ctl n=612, -14.7%, t_day -3.92). That is ordinary short-dated variance premium, not an event effect.

**Verdict:** event-desk options tests 1 and 2 are closed. Nothing goes to validation.

### RSI(2) regime filters (pre-registered 2026-12-18): F2 "broad dip" passes, F1 "high volatility" fails

Variants of `qc/edge_rsi2_futures.py` v2 that differ only in FILTER
(`qc/edge_rsi2_futures_f_{none,broad,atr}.py`). The "none" run reproduces v2 exactly: 166 trades,
CAGR 14.005%. Grade: `reports/qc/2026-12-18-edge_rsi2_filters-grade.py`.
P2 = 2025-07-01..2026-11-30.

| Run | CAGR / DD | CAGR/DD | Trades | Mean/trade | P2 return / DD | P2 return/DD | P2 trades | P2 mean |
|---|---|---|---|---|---|---|---|---|
| none (v2) | 14.005% / 12.0% | 1.167 | 166 | +0.528% | +40.88% / 9.05% | 4.52 | 69 | +0.806% |
| broad (F2): enter only if >= 2 of 4 ETFs have RSI(2) < 10 | 14.741% / 12.2% | 1.208 | 148 | +0.616% | +49.64% / 8.83% | 5.62 | 63 | +1.021% |
| atr (F1, peeked): ATR% above its 252-day median | 3.965% / 7.8% | 0.508 | 64 | +0.493% | +9.77% / 8.15% | 1.20 | 26 | +0.593% |

- **F2 PASSES every pre-registered item**: CAGR/DD, mean per trade, P2 return/DD and P2 mean
  all beat "none", and it keeps 89% of the trades. The gain is modest.
- **F1 FAILS**: P2 mean +0.593% vs +0.806%, and P2 return/DD 1.20 vs 4.52. Closed.
- **How F2 works: by entering later, not by skipping losers.**
  - Net trades fall by 18, but F2 dropped 37 trades and added 19.
  - The 37 dropped "lone-index" dips were winners: mean +0.596%, 70% hit. That is about the
    rule's own average, so the stated mechanism (single-index dips keep falling) is NOT what
    the data shows.
  - The 19 F2-only trades are mostly the same dips entered 1-5 days later, once a second index
    joined: mean +1.349%, 79% hit.
  - The 129 trades in both runs are identical (+0.502%).
  - So F2's edge comes from waiting for a broader, deeper dip.
- **Caveats.**
  - Same 4-year window the base rule was chosen on. Only F2's design is unpeeked.
  - The gain rests on 19 trades.
  - Forward test: F2 is replayed from the recorded forward rows as a parallel variant. The v2
    record is unchanged (head of desk).

### RSI(2) exit variant X-RSI70 (pre-registered 2026-12-18, 35e7d1a): FAILS

`qc/edge_rsi2_futures_x_rsi70.py`: v2 with one change, exit when RSI(2) > 70 instead of the close
above SMA5 (10-session cap kept). QC run 50275230868; numbers read from
`reports/qc/2026-12-18-edge_rsi2_futures_x_rsi70.json`.

| Item (bar) | v2 (f_none) | X-RSI70 | |
|---|---|---|---|
| 1. CAGR/DD >= 1.167 | 14.005% / 12.0% = 1.167 | 16.315% / 14.6% = 1.117 | fail |
| 2. P2 mean/trade >= +0.806% | +0.806% (69) | +0.951% (66) | pass |
| 3. max DD <= 13.0% | 12.0% | 14.6% | fail |
| 4. not 2026-only (Y2023..25 not all worse) | +1.8 / +17.0 / +8.5 | +0.5 / +25.4 / +9.2 | pass |
| Mean hold, sessions (exposure) | 3.53 | 4.58 (13 cap exits) | +30% trigger 4.59 not reached |

- It earns more by holding longer (158 trades, mean +0.618% vs +0.528%), but its drawdown grows
  faster than its return. Closed. The SMA5 exit stays.

### Short-horizon index-futures ideas: well dry for now (swing desk, 2026-12-18)

After RSI(2) v2 (+ F2), every short-horizon index/futures idea tried on 2026-12-18 failed. Most
were the same dip-reversion trade rearranged. Do not reopen without a new mechanism.

| Idea | Where | Why it failed (one line) |
|---|---|---|
| RSI(2) on metal micros | `qc/edge_rsi2_metals.py`, QC | CAGR 0.6%, DD 22.2%; 2023 and 2026 negative. Metals do not revert on a 2-day dip |
| IWM–QQQ relative value (z of 5-day spread) | `reports/2026-12-18-iwm_qqq_rv_precheck.py` | 6 round trips, −5.73% on discovery. The spread trends, it does not snap back |
| Broad dip, buy least-fallen index | `reports/2026-12-18-broad_dip_least_fallen_precheck.py` | 3 signals; pick lags same-day basket by 0.63%. Least-fallen rebounds least |
| RSI(2) exit on RSI > 70 | `qc/edge_rsi2_futures_x_rsi70.py`, QC | CAGR/DD 1.117 < 1.167, DD 14.6%. Longer holds add drawdown faster than return |
| Turn of month | `qc/edge_tom.py`, QC (earlier; the swing desk re-proposed it, not knowing) | +4.2%/yr, DD 12.4%, 2024 −5.6%. A textbook anomaly, mostly gone |

### 2026-12-18 addendum: test 1 rerun on scheduled earnings only (swing-desk audit 10f1105)

Audit reproduced: 135 same-name 2.02 pairs under 50 days apart, covering 125 of 1,055 discovery events (11.8%). For those events, entering at the prior close was lookahead, and their off-cycle moves also sat in the "last 8".

Fix:
- `edgar_events.scheduled_202` drops the earlier filing of each such pair. It is a calendar proxy: it uses the later filing's date to label, never as a live signal. Output: `catalysts/earnings_202.csv`, 35,986 filings, 2,775 flagged off-cycle. Embedded list: 2,293 → 2,150.
- Per-event rows: `reports/qc/2026-12-18-ev_earnings_iv.events.csv` (681 rows, from the backtest log via `run_qc.logs`).
- Intrinsic-fallback exits: 0 of 236 IC, 0 of 633 CAL, 0 of 617 STR. The counter sits in the only fallback path and has not been exercised by a test.

Rerun (run 50280801833, backtest a217e880…), discovery:

| Cell | n | Mean | Median | t_wk |
|---|---|---|---|---|
| IC.rich | 76 | −11.8% | +11.7% | −2.03 |
| IC.all | 236 | −8.1% | | −2.46 |
| CAL.all | 633 | −20.9% | | −8.44 |
| CAL.rich | 240 | −20.9% | | −4.90 |
| STR.cheap | 39 | +11.1% | −16.5% | 0.62 |
| STR.all | 617 | +0.1% | | 0.04 |

STR.cheap halved once the off-cycle events left: +36.7% before, +11.1% now. The earlier number was partly the lookahead. The 2023 pre-check now has n=0, because no 2023 event has 8 prior scheduled moves in a list that starts in 2022.

Verdicts unchanged: IC, CAL and STR fail. Test 1 stays closed.
