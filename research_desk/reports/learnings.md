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
| every | E-dclose-d5.PREK | long dclose d5 | `(pre_tight == 1) and (pre_earn_conf_k == 6)` | +32.4 / 2.37 / 2893 | -84.3 / -2.67 / 980 | - |
| entry | PB-pm_ext.1.1 | with_gap pb_pm_ext eod | `pre_dist_hi252 >= -0.07` | +69.5 / 2.34 / 197 | -34.5 / 0.00 / 41 | - |
| entry | PB-pm_ext.1.4 | with_gap pb_pm_ext eod | `pre_pm_vol_ratio >= 0.0277` | +46.5 / 2.34 / 1526 | -6.8 / -0.26 / 107 | - |
| entry | F3 | against_gap or15 d1 | `gap_dir > 0` | +47.5 / 2.32 / 5726 | +10.9 / 0.50 / 698 | - |
| entry | R1.1.2 | against_gap close d2 | `or15_pb_delta_prev_dist >= 0.0618` | +52.4 / 2.32 / 1717 | -18.4 / -0.55 / 204 | - |
| bias | B-dclose-d2.F.1.3 | against_gap dclose d2 | `(gap_dir > 0) and (d0_gap_held == 0.0)` | +77.2 / 2.20 / 2954 | +73.0 / 0.95 / 1026 | - |

## Dead ends (reliable losers in discovery)

| stage | node | trade | condition | discovery | validation | holdout |
|---|---|---|---|---|---|---|
| penny | N-dopen-eod | with_gap dopen eod | `True` | -368.0 / -7.59 / 1678 | - | - |
| events | E-8k_502-eod-L | long evopen eod | `family == '8k_502'` | -31.0 / -5.88 / 5787 | - | - |
| events | E-8k_801-d10-L | long evopen d10 | `family == '8k_801'` | -104.0 / -5.70 / 7057 | - | - |
| scalp | S-t1400-m15 | with_gap t1400 m15 | `True` | -2.6 / -5.16 / 17270 | - | - |
| every | E-dclose-d1 | long dclose d1 | `True` | -10.4 / -5.06 / 185942 | - | - |
| events | E-8k_502-d10-L | long evopen d10 | `family == '8k_502'` | -87.2 / -5.03 / 5787 | - | - |
| penny | N-dclose-d1 | with_gap dclose d1 | `True` | -195.0 / -4.71 / 1678 | - | - |
| events | E-8k_502-d1-L | long evopen d1 | `family == '8k_502'` | -38.6 / -4.70 / 5787 | - | - |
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

## 2026-12-19: SPY 0DTE short premium (pre-registered, 0c07cf1): fails

Source: `reports/qc/2026-12-19-odte_spy.json` and `.log.txt.gz`, runs 50528884619 and 50529415395 (identical cells). 2023 is a pre-check. Discovery is 2024-01-02..2025-06-30, with macro event days excluded. Fills at f = mid ± f × spread on every leg.

**Primary cell: IFLY, 14:00 entry, held to 15:55.** n=276 days over 79 weeks.

| Fill | Mean | t_wk |
|---|---|---|
| mid | +3.1% | 1.71 |
| 0.10 | +2.4% | 1.35 |
| 0.25 | +1.4% | 0.79 |

- At f = 0.10: hit rate 66%, both halves positive, ex-crash positive.
- Max drawdown $785 per 1-lot, which is 2.2× the median risk.
- It fails the bar at t ≥ 2, including at mid.
- 2023 pre-check: +0.9%, t 0.81.

**Secondary cells (23).** None reaches t ≥ 3.
- The best are IFLY 14:00 with the target/stop exit (+1.9%, t 1.17) and IC1 14:00 held to 15:55 (+1.0%, t 0.76).
- The target/stop exit is worse than holding in every structure.
- The BWB was rarely tradeable: no credit on 1,242 attempts, too wide on 490.

**Conditioning (IFLY, held to 15:55, f = 0.10).** The 14:00 low range ratio cell (range ≤ 2.98 × IM) shows +6.1%, t 3.10, n=119. It fails the pre-registered rule: it beats its unconditional cell by only t 1.42, below the required 2. All 11 other conditioning cells have |t| < 1.5.

**Costs.** Noah is right about the quotes. The median quoted spread is $0.01 on ATM and wing legs at every entry time; ATM p90 is $0.06 at 10:00 and $0.02 later. Costs are not what sinks it: the primary is only t 1.71 at mid.

**Expiry sensitivity, not a test.** The same primary trade held to the settle instead of closed at 15:55: +9.1%, t 3.93 in discovery, but only +0.8%, t 0.70 in 2023.
- The 327 discovery rows reproduce it. The settle payoff beats the 15:55 cost to close by a mean $0.20 per share, while SPY moved a median $0.38 in those five minutes.
- It is not measurable as an SPY rule. SPY options are American and physically settled, and exercise uses the after-hours price, so a short leg near the money is not settled at the 16:00 print.
- It would need its own pre-registration on SPX (cash-settled, European), and the 2023 non-replication is a warning.

**Verdict:** the pre-registered SPY 0DTE line fails. SPX is not tried under this pre-registration.

### M6 pre-earnings IV-ramp straddle (swing desk, pre-registered 2026-12-19): discovery pass, fill-sensitive, validation pending

`qc/ev_iv_ramp.py` (eb4167c), QC run 50538890180, numbers read from
`reports/qc/2026-12-19-ev_iv_ramp.json`. Long ATM straddle at the first monthly after the report, bought 10
sessions before the first public session and sold the session before (never held through the release);
240 top-ADV tight names; discovery 2024-01..2025-06. Control: same name, 25 sessions earlier, similar DTE.

| Cell | n | mean | median | t_wk | halves | ex-crash |
|---|---|---|---|---|---|---|
| Event, 10% fills | 1321 | +3.37% | -2.78% | 2.40 | +5.19 / +1.24 | +3.87% |
| Event, 25% fills | 1321 | +0.90% | -4.88% | 0.67 | +2.91 / -1.44 | +1.47% |
| Control, 10% fills | 971 | -1.28% | -11.37% | -0.73 | -1.60 / -0.52 | -1.33% |
| Control, 25% fills | 971 | -3.35% | -13.22% | -1.96 | | |

- **Bar: PASS** at 10% fills (n, mean, t_wk 2.40, both halves, Welch vs control 3.82; 3.57 at 25%).
- **Fill-sensitive.** Linear in the fill fraction between 10% and 25%: breakeven at about 30% of the
  spread (0.10 + 3.37 / (2.47 / 0.15) = 0.305). That slope implies entry + exit spread of about 16.5% of
  the debit, i.e. a straddle spread near 8% of mid per side. This is DERIVED, not measured: the discovery
  run did not record spreads. The validation run reports the median entry spread.
- **Mean from the up-move tail.** Underlying up over the hold: n=817, +6.30% (median +0.10%); down:
  n=504, -1.39%. 62% of windows rose (the PREK drift). Equal-weighting up and down gives +2.46%.
- **The decomposition does NOT show the ramp paying for theta.** Events: dIV +9.17 vol points, vega
  +24.14%, theta -26.39%, residual (delta/gamma path) +2.43% of the entry mid, so vega + theta = -2.25%.
  It covers only 972 of 1321 events: 349 lacked an exit IV under the 20%-spread rule, mostly large moves,
  so it leans toward small moves. Read: IV does rise into the report, but theta takes it back; the edge
  over the control comes from the price path (the up-drift and gamma), not from vol alone. Controls: dIV
  +0.47 vp, vega +2.46%, theta -17.99%, residual +10.12%.
- **Same date-known assumption as PREK**: 5 of 10 report dates confirmed public at entry, 0 failed, 5
  unverified (`reports/2026-12-19-earnings_date_confirmation.md`).
- **Validation (pending).** `qc/ev_iv_ramp_val.py` uses the same rule and bar, with dates hard-coded to
  2025-05..12. Its windows come from `research_desk/ivramp_windows.py`, which reproduces the discovery
  windows exactly (`tests/test_ivramp_windows.py`), with names frozen from discovery. The head of desk
  generates the windows; the committed val window files are empty placeholders that make the run refuse
  to start. Added context only: median entry spread, delta-hedged-at-entry mid return, decomposition
  without the spread rule at exit.

## 2026-12-19: 0DTE v2 primary RS-G (SPY IFLY 14:00 on positive-GEX days): fails

Source: `reports/qc/2026-12-19-odte_v2_rsg.json` (run 50541004289). Pre-registration v2 / v2.1 / item 6.

**Days:** discovery 319, of which 270 non-event and unflagged; GEX > 0 on 158, GEX < 0 on 112; 0 flagged.

| Cell (f = 0.10) | n | Mean | t_wk | Notes |
|---|---|---|---|---|
| **RS-G** (GEX > 0) | 158 | +2.4% | 1.63 | hit 71%, h1 +2.8%, h2 +1.9%, ex-crash +2.7%, maxDD $571 (1.3× risk) |
| Control (IFLY, all days) | 270 | +1.8% | 1.05 | maxDD $905 (2.2× risk) |
| GEX < 0 (contrast) | 112 | +0.9% | 0.26 | |

- **RS-G vs control:** mean difference +0.6%, Welch t 0.31. The bar was t ≥ 2.
- **RS-G at other fills:** mid +2.8%, t 1.90; f = 0.25 +1.9%, t 1.25.
- **Verdict:** fails at t ≥ 2 and fails to beat its control. Positive GEX shows a smaller drawdown (1.3× risk vs 2.2×), not a measurable edge. This matches the intraday desk's C2a (t −2.18): no dampening on dealer-long-gamma days.
- **2023 pre-check:** RS-G +2.6%, t 1.26 (n=79); control +0.9%, t 0.69. Three 2023 sessions were flagged.
- **Skips:** early_close 5, no_quote 42, strikes 4, wide 29.
- **GEX data check** (gex_smoke3, January 2024): QC's snapshot matches market_levels gamma within ~1% on every session once t uses the real prior trading day. The "post-holiday mismatch" in gex_smoke2 was a convention error.

### Intraday desk: options/positioning bias scalps closed, 24 rules run, none passes (2026-12-19)

- **Setup.** Bias from options and positioning, then a trade in that direction on MES/MNQ proxies
  at micro cost, discovery 2024-01..2025-06. Three QC measurement algorithms, each analysing in QC
  (the log cap is 100 KB). Tables are in `reports/scalp_options_bias_results_2026-12-19.md`.
- **Dead families:**
  - 0DTE minute-bar aggression
  - intraday and prior-day put/call
  - 0DTE volume share
  - QQQ-SPY put/call
  - dealer GEX regime, flip, pin and charm drift
  - implied vs realized
  - skew shifts
  - VIX9D/VIX
  - value-area levels with or without the P/C bias (Noah's method)
  - auction acceptance / rejection
- **Leans only:** prior-day P/C contrarian, +10 bps a day at t 1.30.
- **Infrastructure learned:**
  - QC keeps 100 KB of log per backtest and per day, so verdicts go in runtime statistics.
  - ObjectStore rows written by one run_qc project are not visible to the next.
  - CBOE daily data arrives on weekends, so derive the prior trading day from equity bars.

## 2026-12-19: SPX 0DTE settle, H1 / H2: validation fail. The SPX settle line is closed.

The single pre-registered validation pass, dispatched once through CI by the head of desk:
run 50544329544, backtest a8a4af6b…, window 2025-07-01..2025-12-31. Source:
`reports/qc/2026-12-19-ev_spx_settle_val.json`. Code `qc/ev_spx_settle_val.py` (f008dfa).

| Cell | n | Mean | t_wk | Halves | Worst week | Max DD (1-lot) |
|---|---|---|---|---|---|---|
| H1 at f = 0.10 (IFLY 14:00 held to settle) | 99 days / 27 weeks | +1.8% | 0.99 | +0.1% / +3.6% | −$3,282 | $6,229 |
| H2 at f = 0.10 (range ratio ≤ 2.983) | 21 | +0.2% | 0.04 | | | $5,766 |

- **H1 at other fills:** mid t 1.01; f = 0.25 +1.8%, t 0.95.
- **H2 vs H1:** mean difference −1.6%, Welch t −0.32. H2 does not beat H1.
- **Event days, reported apart:** n=15, +13.1%, t 1.39.
- **Quoted spreads at 14:00:** ATM median $0.10 (p90 $0.20). Wings median $0.00 (p90 $0.05), which looks like locked or stale QC wing quotes, so the fill sensitivity understates wing costs.
- **Skips:** early_close 3, strikes 11.
- **Verdict:** both fail the t ≥ 2 bar. This matches the 2023 non-replication (+0.8%, t 0.70): the discovery settle effect (+9.1%, t 3.93) was noise. The SPX settle line is closed. No reruns, no variants.
### M6 pre-earnings IV-ramp straddle: validation fail, IV-ramp line closed (2026-12-19)

`qc/ev_iv_ramp_val.py`, QC run 50543974559, numbers read from
`reports/qc/2026-12-19-ev_iv_ramp_val.json`. Same rule and bar as discovery, report dates 2025-07..12.
The windows came from `research_desk/ivramp_windows.py` in CI (495 events, 469 controls; 743 measured).

| Cell | n | mean | median | t_wk | halves |
|---|---|---|---|---|---|
| Event, 10% fills | 379 | -6.17% | -9.43% | -6.84 | -5.63 / -6.77 |
| Event, 25% fills | 379 | -9.15% | -12.43% | -10.66 | |
| Control, 10% fills | 364 | -5.41% | -11.54% | -3.13 | |
| Event, delta-hedged at entry (mid) | 379 | -4.10% | -6.16% | -3.76 | |
| Event, underlying up | 200 | -3.31% | | -2.28 | |
| Event, underlying down | 179 | -9.38% | | -7.76 | |

- **Bar: FAIL.** Mean is negative and Welch t vs the control is -0.45.
- **Decomposition** (now with every event, since the exit IV only needs a bid): dIV +8.22 vol points,
  vega +20.14%, theta -25.70%, residual +1.68%. Same as discovery: IV rises into the report but does
  not pay for theta. Without discovery's up-drift (62% of windows rose then, 53% now), it loses.
- **Median entry spread** 5.98% of the straddle mid (p25 3.64%, p75 10.36%). That is consistent with
  the ~8%-per-side spread derived from the discovery fill slope.
- **Closed. No variants.** The discovery pass came from the price path (up-drift and gamma), not the
  vol ramp. This result is context for PREK's validation (nightly), not evidence either way.

### RSI(2) index signal through SPY/QQQ/IWM/DIA spreads: vehicle test FAIL at pooled t >= 2 (2026-12-19)

`qc/edge_rsi2_options.py` (6feb719), QC run 50545590488, numbers read from
`reports/qc/2026-12-19-edge_rsi2_options.json`. The futures v2 signal, unchanged: 166 signals, the same
as the futures run; no raw-history fallback; no exit leg priced at intrinsic. Window 2022-12..2026-11.
14-30 DTE, one spread = 1 unit of risk. Fills at 10% of the spread unless stated.

| Vehicle | n | RoR mean | median | t_wk | halves | 25% fills | maxDD | ETF ret / option notional-eq per trade | capital per spread (median) |
|---|---|---|---|---|---|---|---|---|---|
| V1 call debit ATM/+3% | 160 | +8.55% | +21.82% | 1.79 | +7.81 / +9.26 | +7.68% | -5.33u | +0.556% / +0.307% | IWM $281 .. SPY $701 |
| V2 put credit ~30-delta, x0.97 | 163 | +3.61% | +8.26% | 1.70 | +4.35 / +2.89 | +3.35% | -2.81u | +0.577% / +0.613% | IWM $510 .. SPY $1,445 |
| N1 call debit $5 ($2 IWM), context | 161 | +5.08% | +17.44% | 1.26 | +4.29 / +5.84 | +2.66% | -4.38u | +0.564% / +0.245% | IWM $106 .. SPY $281 |
| N2 put credit $5 ($2 IWM), context | 154 | +2.73% | +10.01% | 0.97 | +3.36 / +2.08 | +1.83% | -3.68u | +0.542% / +0.386% | IWM $154 .. SPY $401 |

- **Verdict: FAIL at pooled t >= 2.** The signal is positive in every pooled vehicle and in both halves.
  The put credit spread preserves the edge in notional-equivalent terms; the call debit spread loses
  about 45% of it (0.307 / 0.556).
- **Caveat on "preserves".** Notional-equivalent = P&L / (entry spread delta x spot). For a 30-delta
  credit spread the delta is small, and the P&L includes theta, so a ratio above 100% is a
  normalization effect, not evidence of zero cost. Return on risk (+3.61%, t 1.70) is the cleaner number.
- **Fills.** Both 3% vehicles barely move from 10% to 25% fills (index option spreads are tight), unlike
  the single-name straddles in M6.
- **Per-ETF cells are post hoc** (16 cells; e.g. V2 QQQ t 3.75, V1 SPY t 2.21): not promoted.
- **Small size.** Only the IWM narrow spreads fit under $200 per spread (N1 $106, N2 $154; 100% of
  trades). Every 3%-wide spread needs $281-$1,867.
- **Closed. No variants.** The futures vehicle (`qc/edge_rsi2_futures.py`) stays the tested one.
### Intraday desk: non-equity futures events closed; E1 (EIA crude continuation) closed for good (2026-12-19)

- **Discovery:** 7 pre-registered rules, all powered, 0 pass (`reports/futures_events_results_2026-12-19.md`).
  - Treasury coupon-supply concession: T1 +3.3 bps, t 0.45; T2 -5.5.
  - EIA crude continuation E1: +16.5 bps, t 1.98, failed on t alone.
  - EIA gas N1: -16.5.
  - LBMA gold fix G1: +0.4.
  - GSCI roll R1: -3.6, t -2.07, the wrong way.
  - The FX month-end fix was underpowered (18 events).
- **E1v**, the one validation test (head of desk; E1 frozen, VALIDATION 2025-07..12 only, run
  50546220376): n=24, net -9.7 bps, t_day -1.04, control -8.3. FAIL. The discovery t of 1.98 was
  chance; with 167 scans one near-miss is expected. No variants.

## 2026-12-19: 0DTE v2 SPY cells RS-P, RS-W, RS-V, RS-I, BO-G, BO-V: all fail. QQQ / IWM not run (item 7).

Source: `reports/qc/2026-12-19-odte_v2_spy.json` (run 50542365102, code 7ff5272). Bar for each cell
(all secondary), at f = 0.10 on non-event discovery days: n ≥ 80, t_wk ≥ 3, both halves > 0,
ex-crash > 0, and beats its control by Welch t ≥ 2.

| Cell | n | Mean | t_wk | Control (same days) | Welch | Verdict |
|---|---|---|---|---|---|---|
| RS-I 12:00 (IM/RV20 ≥ 1.52) | 152 | −3.4% | −0.88 | −0.7% (all days) | −0.64 | fail |
| RS-I 14:00 (≥ 1.70) | 169 | +0.5% | 0.21 | +2.1% | −0.58 | fail |
| RS-P 12:00 (pin fly) | 26 | −0.2% | −0.02 | −6.6% | 0.58 | fail (n) |
| RS-P 14:00 | 13 | +19.1% | 3.25 | +18.2%, t 3.56 | 0.12 | fail (n; no pin effect over the ATM fly on the same days) |
| RS-V 12:00 (value-area IC) | 25 | −0.1% | −0.02 | +5.8% | −0.96 | fail |
| RS-V 14:00 | 20 | −6.4% | −1.05 | −7.1% | 0.07 | fail |
| RS-W 12:00 (wall IC) | 5 | +5.2% | 1.04 | +6.0% | −0.09 | fail (n) |
| RS-W 14:00 | 2 | | | | | fail (n) |
| BO-G 10:00 (straddle, GEX < 0) | 93 | +0.3% | 0.03 | −9.9%, t −2.32 | 1.19 | fail |
| BO-V 10:00 (debit spread away from value) | 169 | −12.7% | −1.54 | −3.6% | −0.87 | fail |

- **Debit paid as a share of the implied move (median):** BO-G 1.00, BO-V 0.35.
- **RS-I cuts:** the 2023 p67 thresholds were 1.523 at 12:00 (n=179) and 1.696 at 14:00 (n=174).
- **Qualifying days were as rare as the prior expected.** Discovery rows: IF_PIN 43, IC_WALL 7, IC_VA 52, against about 670 ATM flies. The heaviest-OI strikes and value-area edges usually sit outside 0.5–2 implied moves.
- **2023 pre-check:** no cell has |t| > 1.5.
- **Item 7:** no SPY cell reached t ≥ 2 with Welch ≥ 1.5. QQQ / IWM are "not run, SPY cell failed" for every mechanism.
- **Still to run:** the single names (RS-P / RS-W, 1DTE), which run regardless.

## 2026-12-19: 0DTE single names (RS-P, RS-W, 1DTE): underpowered, not run. The 0DTE line is closed.

Power check, counts only with no returns, per the coordinator's rule (pooled n ≥ 80 or the cell is
not run): run 50547707413, `reports/qc/2026-12-19-sn_power.json`, code 0bbfa96. Discovery
Thursdays, AAPL / MSFT / NVDA / TSLA / AMZN / META, into Friday expiry.

**Funnel (each name the same):** 78 Thursdays → 6 earnings weeks skipped → 2 Good Friday weeks (no Friday expiry) → 4 Thursdays with no ATM quote → **66 measured**.

| Name | RS-P: pin within 0.5 IM | RS-P: strikes ok | RS-P: qualify | RS-W: walls in band | RS-W: strikes ok | RS-W: qualify |
|---|---|---|---|---|---|---|
| AAPL | 5 | 0 | 0 | 7 | 0 | 0 |
| AMZN | 4 | 1 | 1 | 3 | 0 | 0 |
| META | 5 | 3 | 3 | 2 | 1 | 1 |
| MSFT | 4 | 4 | 4 | 5 | 5 | 5 |
| NVDA | 9 | 3 | 3 | 2 | 2 | 2 |
| TSLA | 9 | 3 | 3 | 1 | 0 | 0 |
| **Pooled (396 measured)** | 36 | 14 | **14** | 20 | 8 | **8** |

- **Verdict:** both cells are far below n = 80: "underpowered, not run". No returns were computed.
- **Earnings calendar:** `catalysts/earnings_202.csv` was checked complete for these names (4 scheduled 2.02 filings a year, on the real report dates). It does not have `earnings_8k.csv`'s gap-day-only gap. TSLA's quarterly delivery 2.02s are off-cycle and were not skipped, per the scheduled-only rule.

**0DTE line, closed.** Every pre-registered branch has failed or is underpowered:
- v1 SPY (24 cells);
- v1 expiry sensitivity, which became the SPX settle test and failed validation;
- v2 RS-G;
- v2 SPY RS-P / W / V / I and BO-G / V;
- QQQ / IWM not run (item 7);
- single names underpowered.

The one consistent effect across all of it is the ordinary short-dated variance premium on SPY afternoons (the IFLY 14:00 control, t ≈ 1–1.4 at 10% fills). It is too thin to clear the bar, and no tested reason sharpened it.

### Note on the Treasury supply screen (T1/T2, run 50544666102): ZN bar clock (2026-12-20)

QC labels ZN minute bars one hour early: the 08:30 ET release volume peak is labelled 07:30, in both
January and July 2024 (`qc/fut_overnight_smoke2.py`, `qc/fut_clock_smoke3.py`). T1/T2's "15:00"
close was therefore 16:00 ET. The windows were daily close to close, both ends shifted alike, and
each still contained the 13:00 ET auction, so the verdict (fail) stands. GC, CL and NG clocks
checked out at ET.

### R1: RSI(2) replication on sector / asset ETFs: BAR PASS, concentrated in SMH, does not carry to bonds (2026-12-20)

`qc/edge_rsi2_sectors.py` (ebd3fb3), QC run 50594058551, numbers read from
`reports/qc/2026-12-20-edge_rsi2_sectors.json`. Futures v2 signal unchanged, on the ETF itself, 10 bps.

| Cell | n | mean | t_wk | halves | P2 |
|---|---|---|---|---|---|
| Pooled | 190 | +0.439% | 2.51 | +0.442 / +0.436 | +0.588% |
| Timing edge vs drift | 190 | +0.374% | 2.11 | +0.376 / +0.372 | +0.529% |
| SMH | 33 | +1.526% | 2.86 | +1.188 / +1.931 | |
| XLK | 37 | +0.572% | 1.77 | | |
| XLV | 35 | +0.241% | 1.08 | | |
| XLF | 34 | +0.223% | 0.80 | | |
| XLE | 35 | +0.073% | 0.18 | | |
| TLT | 16 | -0.415% | -1.16 | | |

- **Bar: PASS** as pre-registered (n 190, t_wk 2.51, both halves positive).
- **Concentration (head of desk flag).** SMH supplies 50.4 of the 83.4 summed percent. Ex-SMH: 157
  trades, mean +0.21% (exact, from the cells). The ex-SMH t is NOT in the runtime statistics. Combining
  the per-ETF standard errors as if independent gives t of about 1.4, an upper bound since the ETFs move
  together in the same weeks. The V2 run (next) prints the exact ex-SMH t on the same signals.
- **Does not carry to bonds.** TLT -0.42% (n=16). The claim is "equity baskets", not "general".

### R3: variance premium after VIX spikes: FAIL (2026-12-20)

`qc/vrp_after_spikes.py` (c94ace5), QC run 50594259438, numbers read from
`reports/qc/2026-12-20-vrp_after_spikes.json`. SPY ~30-delta put credit spread, 14-30 DTE, 10 sessions.

| Cell, 10% fills | n | RoR mean | median | t_wk | halves | P2 | worst | maxDD |
|---|---|---|---|---|---|---|---|---|
| Spike entries (VIX >= 1.2 x 20d avg, next session) | 71 | +4.43% | +17.55% | 0.96 | +7.79 / +2.24 | -3.15% | -100.3% | -2.95u |
| Control: every session | 993 | +3.61% | +13.75% | 2.34 | +4.05 / +3.17 | +6.05% | -100.8% | -16.63u |

- **FAIL:** t 0.96, Welch vs control 0.22 (0.19 at 25% fills). Spikes add nothing over an ordinary day.
- **Context, not a finding.** The every-day spread's +3.61% (t 2.34) comes with a -16.6-unit drawdown
  and -100% worst trades. Over 2022-12..2026-11 that is mostly short-put bull-market beta, not an edge.

## 2026-12-20: scheduled corporate events (E1–E5): power check only, no returns computed

Pre-registration and power numbers: `reports/strategy_drafts/EV-scheduled-events-preregistration.md`
(a2def5a). Runs 50593758807 (events_power) and 50594516498 (pdufa_power), counts only. "Liquid" =
price ≥ $10, ADV20 ≥ $20M and options listed, at decision time. Window: discovery.

| Idea | Qualifying events | Verdict |
|---|---|---|
| E1 IPO lockup expiry | 22 of 236 IPOs with a lockup in discovery | underpowered, not run |
| E2 S&P 500 add / delete | ~24 changes; S&P 400/600 sources return 403 | underpowered, not run |
| E3 quad-witching week | 6 | dropped |
| E4 PDUFA (own) | ≤ 51 on 29 names | underpowered, not run |
| E5 ex-dividend (own) | 2,343, powered | **no-go** (coordinator): a stock trade on a ~0.5% dividend that Noah cannot express through options or futures at an edge that survives |

### Intraday desk: the whole intraday program closed, 180 scans, 0 passes (2026-12-20)

Discovery 2024-01..2025-06 throughout; validation was spent once (E1v); holdout untouched.
Detail is in the dated reports under `reports/`.

| Batch (report) | Rules | Passes | Closest |
|---|---|---|---|
| Scalp tree nodes on 35-47 liquid names and ETFs (`scalp_tree.md`) | 33 nodes | 0 | In-play 10:00 + ORB breakout +31.6 (t 1.69) |
| Timing families: flush buys, lead-lag, sweeps, gap runs, first hour, cross-asset, intraday momentum (FH1), sector, lunch (`scalp_screen_2026-12-18.md`) | 44 scans | 0 | Effects of 1-5 bps gross, the size of the 3 bps cost |
| Event-conditioned: 8-K / Form 4 overnight, high days-to-cover gap-ups, event-day first 30 min (same report) | 14 | 0 | Event-day momentum to the next open +16.9 (t 1.27, n 266) |
| Futures re-cost (57 rules at micro cost) and futures-native scalps (`scalp_futures_2026-12-19.md`) | 57 + 15 + 3 controls + 2 post hoc | 0 flips | Post-hoc O6 mirror, pruned (S-t1000-eod.3) |
| Options / positioning bias: flow, chain state, profile / auction (`scalp_options_bias_results_2026-12-19.md`) | 24 (+1 underpowered) | 0 | **C9c prior-day P/C contrarian +10 bps a day, t 1.30** |
| Non-equity futures events: Treasury supply, EIA, LBMA gold, GSCI roll (`futures_events_results_2026-12-19.md`) | 7 + E1v | 0 | E1 EIA crude continuation, t 1.98 in discovery; **E1v validation FAIL** (-9.7, t -1.04) |
| Overnight / pre-market and published methods (`futures_overnight_results_2026-12-20.md`) | 13 | 0 | **O5 overnight premium +3.5 gross, ex-crash t 1.92** |

**Published methods, tested as published.** All failed on MES/MNQ in 2024-25:
- Zarattini-Aziz-Barbon noise breakout: t 0.97.
- Heston-Korajczyk-Sadka periodicity: reverses, t -3.73.
- Boyarchenko-Larsen-Whelan European-open drift: about 0.
- Baltussen et al. last-30-minute momentum: reverses, t -2.49; more so on negative GEX, t -2.20.
- Gao-Han-Li-Zhou (FH1): absent.

**Losers clearing |t| > 2 were never flipped:**
- C2a, positive-GEX fades: t -2.18.
- R1, GSCI roll: t -2.07.
- P2, P4a, P4b, as above.

**Verdict.** At micro or 3 bps cost and 5-minute to overnight holds, neither single names nor index,
rates, energy or metals futures showed a timing edge in 2024-25 that survives its own pre-registered
gate. Flow, positioning, levels, scheduled events and the published methods all failed. Do not
re-open these families without a new data source the program has not had: tick-level order flow,
true customer-signed option flow, or news-event timestamps at the second.

**Leans recorded, not leads:** C9c, O5 ex-crash, E1 (closed by E1v).

**Infrastructure learned:**
- QC keeps 100 KB of log per backtest and per day: put verdicts in runtime statistics.
- ObjectStore rows are not visible across run_qc projects.
- CBOE data arrives on weekend days.
- QC's ZN minute bars are labelled 60 minutes early.
- The micro-futures cost is `MICRO_COST_BPS` / `FUTURES_EVENT_COST_BPS`.
### R2, O1, O2, O3 (swing desk new line, 2026-12-20): none passes

Numbers read from `reports/qc/2026-12-20-{vix_term_relief,vol_managed_index,vix_basis,rsi2_bear_fade}.json`.

- **R2, VIX/VIX3M backwardation-to-contango flip, long SPY 10 sessions** (`qc/vix_term_relief.py`, run
  50594834690): **FAIL.** 19 flips; 13 traded, 6 fell inside a hold. +0.583% per trade, t_wk 0.51,
  halves +2.821 / -0.089. Edge vs drift -0.004%. VIX3M data present (1024 points).
- **O1, Moreira-Muir volatility-managed exposure, as published** (`qc/vol_managed_index.py`, run
  50595026009): **FAIL.**
  - Full window: CAGR 11.74%, DD 12.21%, beats the 0.90x constant benchmark at matched DD (11.74% vs 11.17%).
  - It loses both halves at matched DD: h1 19.08% vs 24.38%; h2 4.89% vs 7.72%.
  - Monthly difference -0.285%, t -1.30. Weights averaged 0.895x and hit the 1.5x cap in 109 days.
  - The binary tweak fails everywhere (monthly difference -0.367%, t -1.30).
  - In 2022-12..2026-11, cutting exposure in high vol cost more than it saved.
- **O2, Simon-Campasano VIX futures basis, as published, unhedged** (`qc/vix_basis.py`, run 50595352640):
  **FAIL.**
  - Weekly -0.054 points, t -0.56, total -11.4 points per VX. Worst week -5.90, max DD -21.73.
  - 85 trades: 67 shorts +0.128 each, 18 longs -1.103 each. The backwardation longs are what lose.
  - Tweak (short only when VIX < VIX3M and below its 20-day average; cover on backwardation or a 1.2x spike):
    +0.138 points a week, t 1.60, 57 trades at +0.506. It fails the t >= 3 rule for a tweak of a failed
    published version.
  - Tweak tail: worst week -5.40 points, max DD -15.10 points (-$15,100 per VX, -$1,510 per VXM).
- **O3, RSI(2) mirror short below SMA200** (`qc/rsi2_bear_fade.py`, run 50595482918): **UNDERPOWERED**, n=17
  (IWM 10, SPY 3, QQQ 3, DIA 1), pooled -0.598%. No verdict, as pre-registered.
- Closed, no variants. Of the new line, only R1 (sector-ETF RSI(2), equity baskets) passed; its V2
  vehicle (`qc/edge_rsi2_sectors_v2.py`) is queued.

### R1 vehicle (V2 put credit on the sector-ETF RSI(2) signals): FAIL; R1's pass is SMH (2026-12-20)

`qc/edge_rsi2_sectors_v2.py` (5ace025), QC run 50595626177, numbers read from
`reports/qc/2026-12-20-edge_rsi2_sectors_v2.json`.

| Cell, 10% fills | n | mean | t_wk | halves |
|---|---|---|---|---|
| V2 return on risk, pooled | 153 | +2.27% | 1.28 | +3.60 / +0.41 |
| V2, 25% fills | 153 | +1.07% | | |
| V2 ex-SMH | 120 | +0.79% | 0.41 | +2.15 / -1.17 |
| V2 SMH alone (post hoc, 1 of 6 cells) | 33 | +7.64% | 2.35 | |
| ETF return on the same entries | 153 | +0.48% | 2.38 | +0.49 / +0.46 |
| ETF return ex-SMH, same entries | 120 | +0.19% | 1.04 | +0.31 / +0.00 |

- **Verdict: R1's PASS is SMH-concentrated. Ex-SMH t is 1.04, so the replication FAILS as a general claim.
  The vehicle fails.** No variants. SMH alone is post hoc and is not promoted.
- **Why Signals = 237 here vs 190 in R1 (head of desk query).** Same signal code, different bookkeeping.
  - edge_rsi2_options.py counts a signal BEFORE trying to enter.
  - When every vehicle's entry is skipped (here: V2 EntrySpread 71, NoStrikes 13), no position opens, and
    the next session can signal again on the same dip: counted again, and sometimes entered a day or more
    later.
  - 153 entries + 71 + 13 skipped = 237 exactly.
  - R1 (`qc/edge_rsi2_sectors.py`) always enters, so its 190 is the correct count of trades under the rule.
  - Consequence: the V2 run's 153 entries are a partly DELAYED subset of R1's trades (XLK 21 vs 37, XLV 16
    vs 35; SMH 33 = 33, none skipped). So the ex-SMH t of 1.04 is on that subset, not exactly R1's 157
    ex-SMH trades. It agrees with the upper bound of about 1.4 estimated from R1's per-ETF cells.
  - Same pattern in `qc/edge_rsi2_options.py`: harmless there (Signals 166 = the futures run), because
    a retry needs all four vehicles to fail.

### PREK-P (E-dclose-d5.PREKP): pruned; one conditional validation pass, decided 2026-12-20 (do not re-litigate)

- **Discovery** (915e02f): n=2648, +29.0 bps SPY-adjusted, t_day 1.90 (ex-crash 1.65). Pruned by the
  tree gate (T_MIN = 2.0); the head of desk keeps the gate and T_MIN unchanged.
- **Predicted date** = a past SCHEDULED report (earnings_202.csv) + 364 days, as the first public session;
  every past report projected on its own, no actual later report used (head of desk: "the right call").
- **Head of desk decision (2026-12-20 07:49 UTC):**
  - PREK (E-dclose-d5.PREK, actual date) validates through the nightly as already approved.
  - ONLY IF PREK passes validation: one CI validation pass of PREK-P on 2025-07..12, through a hard-coded
    validation script (as ev_iv_ramp_val), bar t >= 2, both halves > 0, beats the control.
  - IF PREK FAILS validation, PREK-P closes with it. No other route.
- Recorded here, not in the node: evaluated nodes are never edited.

## 2026-12-22 — E-dclose-d5.PREK validation (head of desk)
- Nightly run 50972585330 (success, cache saved). PREK VALIDATION FAIL: n=980, -84.3 bps excess, t_day -2.67; both halves negative (-61.0 / -107.3); control -14.2.
- Discovery was +32.4 bps, t_day 2.37 (already peeked by the M2 diagnostic) — the run-up did not hold out of sample; it reversed.
- Per the pre-registered conditional (906cada): PREK fails, so PREK-P closes with no validation pass. Pre-earnings run-up line closed.

## 2026-12-22: FINRA short interest, cross-sectional (P1 / T1 / T2): all fail at stock level. No vehicle priced.

Pre-registered at 0fed0bb (`reports/strategy_drafts/EV-shortint-preregistration.md`); GO from the
head of desk on 2026-12-22. Code: `research_desk/shortint_screen.py`, 3 tests, each seen red under
mutation.

**Setup.**
- Universe: the tight set on the entry session, with a FINRA row. 16,475 rows in 36 periods
  (entries 2024-01-02..2025-06-12).
- Entry: the close of the session after the loader's stamp (FINRA publishes at settlement + 7
  business days; the loader uses + 8 at 23:00 ET, tested).
- Return: `xout_dclose_d10` minus the period's equal-weight universe mean, signed, minus 10 bps.
- t is clustered by period: 36 portfolio returns.

| Rule | n | Periods | Mean | t | Periods > 0 | H1 / H2 | Ex-crash |
|---|---|---|---|---|---|---|---|
| P1 short, top-decile days-to-cover (primary) | 1,667 | 36 | −0.19% | −1.21 | 39% | −0.43% / +0.07% | −0.30% (t −1.86) |
| T1 short, top-decile SI change % | 1,667 | 36 | −0.17% | −1.25 | 39% | −0.09% / −0.25% | −0.19% (t −1.34) |
| T2 long, top-decile days-to-cover with pre_ret20 > 0 | 941 | 36 | +0.01% | 0.03 | 56% | +0.38% / −0.41% | +0.14% (t 0.53) |

**Verdict.**
- P1 fails its t ≥ 2 bar. Its sign is the wrong way: high-days-to-cover liquid names slightly
  outperformed.
- T1 and T2 fail the t ≥ 3 bar that applies once P1 fails.
- The published short-interest anomaly is not present in liquid optionable names over 2024-01..2025-06.
- Not taken to QC. Line closed.

### COT-P, CFTC positioning extremes, contrarian (swing desk, 2026-12-22): FAIL; T1 FAIL; line closed

`reports/2026-12-22-cot_precheck.py` (header and bar committed at 2c08cfa before the run). Data from
`catalysts/cot.csv` via `cot.py` (0dc9fcc): TFF leveraged funds, disaggregated managed money; usable from
the first session after the Friday release. Williams 156-week min-max COT Index; > 90 short, < 10 long;
open -> close 5 sessions later on ETF stand-ins, micro costs. Discovery 2024-01..2025-06. 6E dropped (no proxy).

| Rule | n | mean net | t_wk | halves | drop-one | 50% cap | verdict |
|---|---|---|---|---|---|---|---|
| COT-P (published) | 82 | -36.4 bps | -1.43 | -26.0 / -60.1 | fails | fails | FAIL |
| T1, weekly change in positioning, deciles | 110 | +18.9 bps | 0.52 | +20.5 / +17.0 | ok | fails | FAIL (needs t >= 3) |

- **COT-P by market:**
  - GC: n=37, -62.1 bps. Fading managed money at its 3-year long extreme lost as gold kept rising; 77% of the loss.
  - ZN: n=26, -29.0 bps, measured through TLT (duration mismatch; no pass to re-price).
  - RTY: n=8, -50.7. NQ: n=6, -3.6. CL: n=5, +98.6. ES: 0 extreme weeks.
- **T1 by market:** CL n=26 +79.6 bps (100% of the sum), NQ n=14 +102.5, GC n=5 +69.3, ES n=16 -38.1,
  RTY n=25 -42.6, ZN n=24 -4.4.
- Closed. No variants; T2 ("with the speculators") was not approved, because it is the sign flip of a failure.

## 2026-12-22: Treasury auction RESULTS (R1 / R2 / R3) as next-session ZN direction: all fail

Pre-registered: `reports/strategy_drafts/EV-treasury-results-preregistration.md`, b7e0da3; GO from the
head of desk. Code `qc/fut_auction_results.py` (07de1b5), run 50997458213.

**Setup.**
- 125 of 126 discovery auctions matched a ZN close. One lacks the next session's close.
- Trade: from the 15:00 ET settle on the auction day (QC label 14:00) to the next 15:00 ET settle.
- Cost 1.7 bps. t is clustered by week: 54 weeks.

| Rule | n | Mean | t_wk | Weeks positive | H1 / H2 | Ex-crash | Welch vs baseline |
|---|---|---|---|---|---|---|---|
| R1 bid-to-cover vs trailing 6 (primary) | 125 | −1.5 bp | −0.44 | 50% | +1.0 / −4.0 | −3.2 | 1.04 |
| R2 dealer share (high = weak → short) | 125 | −2.7 bp | −0.93 | 47% | −5.4 / −0.0 | −3.7 | 0.76 |
| R3 indirect share (high = strong → long) | 125 | +0.1 bp | 0.04 | 49% | −0.3 / +0.5 | +1.8 | 1.39 |
| Baseline: long after every auction (control) | 125 | −6.1 bp | −2.00 | 42% | −8.9 / −3.3 | −6.0 | |

**Per tenor, n / mean bp.** No tenor carries any rule.

| Tenor | R1 | R2 | R3 |
|---|---|---|---|
| 2y | 18 / −2.4 | 18 / −5.7 | 18 / −2.4 |
| 3y | 18 / +3.0 | 18 / −1.2 | 18 / +3.2 |
| 5y | 16 / +1.9 | 16 / +10.0 | 16 / −5.5 |
| 7y | 19 / −6.4 | 19 / −9.3 | 19 / −5.4 |
| 10y | 18 / +0.0 | 18 / +9.4 | 18 / +9.7 |
| 20y | 18 / +4.1 | 18 / −1.4 | 18 / +0.8 |
| 30y | 18 / −9.9 | 18 / −19.2 | 18 / +0.1 |

**Verdict.**
- R1 fails its t ≥ 2 bar. R2 and R3 fail the t ≥ 3 that applies once R1 fails.
- The control's −6.1 bp (t −2.00) runs against the published post-auction recovery. It is a control,
  not a tested rule, and is not promoted or flipped.
- Line closed.

### INS-OPP, opportunistic insider purchases, long 20 sessions (swing desk, 2026-12-22): FAIL; T1, T2 FAIL; line closed

`qc/insider_opp.py` (07dc28c, committed before the run), QC run 51000015668 (one run, queued by the swing
desk at the head of desk's direction). Numbers read from `reports/qc/2026-12-22-insider_opp.json`; BAR as printed:
`OPP=FAIL T1=FAIL T2=FAIL`. Entries from `insiders.py` (SEC Form 4 data sets; CMP 2012 routine/opportunistic),
tight set, one per name per 20 sessions, open -> close 19 sessions later, 10 bps, excess vs the same
name's every-session control on QC bars. Missing entries 0. Control: 99 names, mean of name means +0.72%.

| Rule | n | mean excess | t_wk | halves | raw mean | drop-one min | max name share |
|---|---|---|---|---|---|---|---|
| INS-OPP (primary) | 85 | +0.86% | 0.86 | +1.33 / +0.51 | +1.95% | +0.47% | 47% (EL) |
| T1 cluster, separate filings | 82 | +0.82% | 0.74 | -0.32 / +1.85 | +1.67% | +0.41% | 51% |
| T2 CEO/CFO >= $100k | 60 | +0.15% | 0.15 | +0.83 / -0.41 | +0.06% | -0.15% | 198% |

- **FAIL.** INS-OPP fails on t (0.86 < 2) and on concentration: EL's two entries (+17.1% each) give 47% of
  the summed excess. T1 and T2 are far from the t >= 3 a tweak needs.
- **Overlap:** 31 of 85 INS-OPP entries were in the event desk's pruned E-form4_buy-d5-L.1 cluster node.
- Closed, no variants. `insiders.py` and `catalysts/insider_buys.csv` stay as reusable data.
