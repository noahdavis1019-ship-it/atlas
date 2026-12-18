# Intraday desk: hypothesis screen, 2026-12-18

The coordinator asked for genuinely different intraday hypotheses, screened fast on the scalp table.
Discovery window only: 2024-01..2025-06, 35 symbols, 3 bps cost. Every rule was written with fixed
thresholds before its outcome was seen. All 14 measurements are added to `scans` in scalp_nodes.json.
"halves" are the mean in bps for 2024-01..09-14 and 09-15..2025-06; ex-crash excludes 2025-03/04.

| # | Family / rule | decision -> exit, side | n | mean bps | t_day / days | halves | ex-crash |
|---|---|---|---|---|---|---|---|
| LP1 | Liquidity provision: 15-min flush <= -0.5 ATR, relvol < 1.5 (no-news proxy), single names | t1030 m30 long | 9 | -2.3 | -0.08 / 8 | -11.1 / 2.1 | -2.3 |
| LP2 | same, afternoon | t1400 m30 long | 0 | - | - | - | - |
| LP1b | 15-min flush <= -0.25 ATR (5th pct; LP1's 0.5 ATR is rarer than the 1st pct), relvol < 1.5 | t1030 m30 long | 342 | -4.0 | -0.70 / 146 | -21.2 / 8.6 | -8.2 |
| LP2b | same, afternoon | t1400 m30 long | 30 | -10.0 | -0.86 / 17 | -15.7 / -2.4 | -5.8 |
| LP3 | control: flush <= -0.5 ATR with relvol >= 2 (news proxy) | t1030 m30 long | 35 | +124.9 | 2.78 / 14 | -49.8 / 147.4 | +15.9 |
| LP3b | control: flush <= -0.25 ATR with relvol >= 2 | t1030 m30 long | 101 | +41.2 | 1.20 / 63 | -13.5 / 71.5 | +3.8 |
| LL1 | Lead-lag: SPY up >= 0.3% in 30 min, name flat or down -> catch-up | t1030 m30 long | 115 | +3.6 | 0.38 / 29 | -13.2 / 10.0 | -7.1 |
| LL2 | SPY down >= 0.3% in 30 min, name flat or up -> catch-down | t1030 m30 short | 167 | -8.5 | -0.89 / 37 | -5.6 / -10.3 | -13.7 |
| LL3 | QQQ up >= 0.5% from open, tech name not up -> catch-up (sector proxy) | t1030 m60 long | 115 | -30.4 | -1.95 / 46 | -3.5 / -48.9 | -20.4 |
| SW1 | Sweep: just above prior-day high (0-0.1 ATR), new 5-min HOD -> reversal | t1030 m15 short | 101 | -4.8 | -1.44 / 78 | -0.6 / -8.1 | -6.0 |
| SW2 | Sweep: just below prior-day low, new LOD -> reversal | t1030 m15 long | 94 | -4.9 | -1.20 / 71 | -12.4 / 2.2 | -6.3 |
| OI1 | Overnight vs intraday: 2nd straight up-gap >= 0.5% -> fade the day | t0945 eod short | 1205 | -18.8 | -1.31 / 310 | -7.1 / -29.5 | -11.0 |
| OI2 | 2nd straight down-gap -> buy the day | t0945 eod long | 864 | +11.7 | 0.48 / 248 | 12.6 / 11.2 | +5.7 |
| FH1 | First hour -> rest of day: >= 1 ATR from open by 10:30 on normal volume -> momentum | t1030 eod with_gap | 164 | -16.8 | -1.03 / 105 | -19.7 / -12.7 | -20.1 |

## Reading

- Nothing is near the gate (t_day >= 2, both halves > 0, ex-crash > 0). No node is proposed from this screen.
- Liquidity provision: quiet flushes do not bounce within 30 minutes. Flushes on news-volume bounce only
  in the 2025-03/04 crash (LP3 ex-crash +15.9 on 35 rows; LP3b +3.8).
- Lead-lag: laggards do not catch up within 30-60 minutes. In LL3 a tech name lagging a strong QQQ keeps
  lagging (-30 bps), which reads as stock-specific bad news, not delay.
- Sweeps of prior-day extremes neither reverse nor follow through at 15 minutes.
- Two-day gap runs: a second up-gap is not faded (OI1 short loses); a second down-gap gets a small,
  stable bounce (OI2 +11.7, halves 12.6/11.2) that is far from significant.

## Families not testable on this table (data needed)

- Sector-ETF lead-lag: needs XLK, XLF, XLE, XLV, XLI, XLY, XLP, XLU, SMH minute bars, and a sector map.
- First hour -> last hour: needs the 09:30-10:30 return as a feature on the 15:00 decision row.
- Lunch-hour breakouts: needs the 11:30-13:30 high/low as features on the 13:30-14:00 rows.
- Cross-asset leading SPY: needs TLT/GLD/USO 5-15 minute returns attached to SPY rows (now separate rows).
- VIX proxy and a news/earnings flag for the scalp rows.

## Second screen, 2026-12-18 02:50 UTC: cross-asset tells and intraday momentum

The sector-ETF build (run 50194441221) was cancelled, so the table on main still has 35 symbols
and none of the new columns. These two families can be built from rows already in the table:
TLT/GLD/USO rows joined onto SPY at the same (date, decision), and each name's early-session return
carried onto its own later rows. Thresholds are deciles or percentiles of the signal, not of outcomes.
Net = after 3 bps; gross = the same rules without cost (both looks counted: 16 scans).

| # | Rule | n | net bps | net t_day | gross bps | gross t_day | halves (net) | ex-crash (net) |
|---|---|---|---|---|---|---|---|---|
| CA1 | TLT 30-min return top decile -> SPY long, 30 min (t1030/1100/1400/1500) | 166 | -1.2 | -0.40 | +1.8 | 0.71 | -3.0 / 0.1 | -0.5 |
| CA2 | TLT bottom decile -> SPY short, 30 min | 170 | -0.2 | -0.19 | +2.8 | 1.18 | 3.0 / -2.2 | -1.5 |
| CA3 | GLD top decile (risk-off) -> SPY short, 30 min | 165 | +1.9 | 0.53 | +4.9 | 1.78 | -1.9 / 4.9 | -3.1 |
| CA4 | USO bottom decile (growth scare) -> SPY short, 30 min | 177 | -0.6 | -0.44 | +2.4 | 0.90 | -1.2 / -0.2 | -2.0 |
| FH1 | Index ETFs: sign of first half-hour (prior close -> 10:00) -> 15:30-close (Gao-Han-Li-Zhou 2018) | 1486 | -3.8 | -3.59 | -0.8 | -0.77 | -3.0 / -4.6 | -3.2 |
| FH2 | Same, all 35 names | 12922 | -3.2 | -3.70 | -0.2 | -0.22 | -2.4 / -3.9 | -2.7 |
| FH3 | Index ETFs, first half-hour move in its top 30% | 446 | -5.9 | -2.67 | -2.9 | -1.05 | -5.4 / -6.2 | -5.0 |
| FH4 | All 35: sign of 09:30-10:30 -> 15:00-close | 12881 | -1.9 | -2.11 | +1.1 | 1.20 | -3.2 / -0.7 | -2.3 |

Reading: the cross-asset tells point the expected way before costs but are smaller than 3 bps, and
GLD -> SPY (the strongest) is the crash only. The published intraday-momentum effect is absent in
2024-01..2025-06 on these names (gross -0.8 bps on the index ETFs). The large negative t_day values
are the cost, not a reversal: gross reversal would also be below cost. Dead ends; no nodes.
Still blocked: sector-ETF lead-lag and lunch-range breakouts (need the cancelled build).

## Third screen, 2026-12-18 08:50 UTC: sector lead-lag and lunch-range breakouts

On the table rebuilt by nightly 50232712219 (47 symbols, 122,196 rows; sector columns on the 26
single names = 55% of rows). Discovery only, 3 bps cost, net. Decile and median cut-offs come from
each feature's own distribution over the stock rows. Decisions t1030/t1100/t1400/t1500 unless stated.
14 scans. "mean" is per trade; t_day is on date-clustered means (the two can differ in sign).

| # | Rule | n | mean bps | t_day | halves | ex-crash |
|---|---|---|---|---|---|---|
| SL1 | Sector 30-min top decile, name lagging its sector (rs_sec_30 bottom decile) -> long m30 | 572 | -9.5 | -1.81 | -5.7 / -12.3 | -4.9 |
| SL2 | Sector 30-min bottom decile, name leading -> short m30 | 602 | +1.6 | -0.61 | 5.9 / -1.9 | +1.3 |
| SL3 | Sector since open top decile, name lagging -> long to close | 586 | +3.9 | -1.61 | -5.9 / 11.7 | -4.6 |
| SL4 | Sector since open bottom decile, name leading -> short to close | 527 | +9.6 | -0.53 | -4.0 / 20.9 | +4.2 |
| SL5 | Name vs sector 30-min bottom decile (pair reversion) -> long m30 | 4204 | -5.2 | -2.22 | -9.1 / -2.2 | -6.0 |
| SL6 | Name vs sector 30-min top decile -> short m30 | 4217 | -2.9 | -1.44 | -1.8 / -3.8 | -3.7 |
| SL7 | Sector 30-min top decile -> name long m30 (spillover) | 4147 | -6.3 | -3.11 | -6.4 / -6.3 | -5.0 |
| SL8 | Sector 30-min bottom decile -> name short m30 | 4058 | +0.5 | -0.88 | 6.0 / -4.0 | +1.9 |
| LR1 | t1400, above a tight lunch range's high (range <= median) -> long to close | 1336 | -3.9 | -0.84 | -1.1 / -6.7 | -4.9 |
| LR2 | t1400, below a tight lunch low -> short to close | 1026 | -7.6 | -0.33 | 3.6 / -16.8 | +1.8 |
| LR3 | as LR1, exit m60 | 1335 | -3.8 | -1.24 | -0.6 / -7.0 | -4.5 |
| LR4 | as LR2, exit m60 | 1026 | -3.7 | -1.16 | 2.2 / -8.6 | +0.3 |
| LR5 | t1500, above the lunch high -> long to close | 3961 | -5.9 | -1.95 | -4.7 / -7.3 | -4.6 |
| LR6 | t1500, below the lunch low -> short to close | 3152 | -5.8 | -2.59 | -6.3 / -5.4 | -2.9 |

Reading: laggards do not catch up to their sector within 30 minutes or by the close, and a strong
sector half-hour does not spill into its names (SL7 loses even before cost: gross about -3.3). Lunch
breakouts fail in both directions, so the afternoon mildly reverts, but by about 3 bps gross, which is
the cost. No rule passes; no nodes. Every coordinator family is now screened.

## Fourth screen, 2026-12-18 11:05 UTC: event-conditioned, longer holds

The coordinator's three tests, on discovery data (2024-01..2025-06), with the bar set before the run:
n >= 30, t_day >= 2, both halves > 0, ex-crash > 0 with t >= 2, and better than the control.
Cost is 3 bps per side, 6 bps round trip.
- **Event join.** The event desk's canonical join: `catalyst_stage.load_flags()` and
  `entry_sessions()`, onto `every_discovery` (499 names, prior close >= $5 = `config.PRICE_MIN`).
- **Short interest.** From `build.apply_shortint`, 95% coverage.
- **Data limit for test 1.** Minute data exists only for the 26 scalp single names, so the
  first-30-minute test runs on their event days only (n = 266).
- 14 scans.

| # | Rule | n | mean bps | t_day | halves | ex-crash (t) |
|---|---|---|---|---|---|---|
| ON0 | Control: non-event sessions, long close -> next open | 179405 | -1.8 | -0.55 | 0.6 / -3.9 | +1.8 (0.65) |
| ON | 8-K 5.02 session, long close -> next open | 1738 | -4.3 | -0.21 | -2.4 / -5.8 | -0.7 (0.83) |
| ON | 8-K 1.01 | 864 | +2.1 | 0.31 | -7.3 / 9.9 | +6.0 (0.79) |
| ON | 8-K 8.01 | 2431 | -0.8 | 0.13 | -1.7 / 0.0 | +3.8 (1.30) |
| ON | Form 4 buy | 826 | +3.0 | 0.77 | 7.4 / -0.2 | +10.5 (1.93) |
| ON | 424B5 offering | 627 | -1.2 | -0.20 | -1.9 / -0.5 | +1.1 (-0.02) |
| ON | NT 10-K (12 joined: few in this universe) | 12 | -73.4 | -1.70 | - | - |
| SQ0 | Control: gap-up >= 3%, long open -> close | 2758 | -70.9 | -1.58 | -31.8 / -88.9 | -11.2 (-1.25) |
| SQ1 | Gap-up, pre_dtc top decile (>= 5.16 days) | 237 | +31.3 | 1.30 | 73.3 / 1.6 | +53.5 (1.38) |
| SQ2 | Gap-up, pre_si_chg_pct top decile (>= +17.5%) | 245 | -121.7 | -2.09 | -7.4 / -151.0 | -21.8 (-1.76) |
| F30 | Event day, scalp names: with the 09:30-10:00 move, 10:00 -> close | 266 | -3.5 | 0.00 | -15.7 / 6.3 | +1.9 (0.17) |
| F30 | with the move, 10:00 -> next open | 266 | +16.9 | 1.27 | 4.3 / 27.0 | +20.6 (1.34) |
| F30 | against the move, 10:00 -> close | 266 | -8.5 | -1.21 | 3.7 / -18.3 | -13.9 (-1.33) |
| F30 | against the move, 10:00 -> next open | 266 | -28.9 | -2.10 | -16.3 / -39.0 | -32.6 (-2.10) |

### Reading

Nothing passes.
- **Overnight.** Event sessions do not carry an overnight premium beyond ordinary sessions. Form 4
  buys are the closest: ex-crash +10.5, t 1.93, but the second half is flat.
- **Squeeze.** High days-to-cover gap-ups hold up better than gap-ups in general (+31 vs -71 bps),
  but t is 1.30 and the second half is flat. A recent jump in short interest marks the worst
  gap-ups (-122 bps), which reads as informed shorting, not squeeze fuel.
- **Event-day momentum held overnight.** Leans positive (+16.9, both halves > 0), on 266 events
  from 26 names only. Worth re-testing if minute data ever covers the event universe; it can't be
  pitched from this table.
