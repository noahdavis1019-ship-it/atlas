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
