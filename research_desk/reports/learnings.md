# What worked and what didn't

Net mean bps per trade / t (daily-clustered) / trades. Discovery 2024-01 to 2025-06, validation 2025-07 to 2025-12, holdout 2026 on; a node sees the holdout once.

## Worked (passed the untouched holdout)

| stage | node | trade | condition | discovery | validation | holdout |
|---|---|---|---|---|---|---|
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
| penny | N-dopen-eod | with_gap dopen eod | `True` | -368.4 / -7.61 / 1681 | - | - |
| scalp | S-t1400-m15 | with_gap t1400 m15 | `True` | -2.6 / -5.16 / 17270 | - | - |
| every | E-dclose-d1 | long dclose d1 | `True` | -10.4 / -5.06 / 185942 | - | - |
| penny | N-dclose-d1 | with_gap dclose d1 | `True` | -194.0 / -4.70 / 1681 | - | - |
| penny | N-dopen-d1 | with_gap dopen d1 | `True` | -270.0 / -4.40 / 1681 | - | - |
| scalp | S-t1530-eod.1 | with_gap t1530 eod | `symbol in ['SPY','QQQ','IWM','DIA']` | -5.2 / -4.35 / 1486 | - | - |
| scalp | S-t1530-eod | with_gap t1530 eod | `True` | -3.7 / -4.32 / 17386 | - | - |
| scalp | S-t1530-m15 | with_gap t1530 m15 | `True` | -2.8 / -4.32 / 17377 | - | - |
| scalp | S-t0945-m15 | with_gap t0945 m15 | `True` | -3.1 / -4.25 / 17539 | - | - |
| every | E-dopen-d1 | long dopen d1 | `True` | -11.0 / -4.09 / 185942 | - | - |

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
