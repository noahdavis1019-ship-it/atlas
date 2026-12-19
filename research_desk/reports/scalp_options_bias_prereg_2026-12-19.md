# Intraday desk: options/positioning bias, then scalp in that direction. Pre-registration, 2026-12-19

**Status:** drafted for head-of-desk review. Nothing has run.

**Frame.** A bias read from options and positioning data, known before the trade. Then a trade in that
direction on the index futures proxies: SPY = MES, QQQ = MNQ, at `MICRO_COST_BPS`.

**Window and gates.** Discovery window 2024-01..2025-06 only. Gates unchanged: n >= 30, t_day >= 2
(date-clustered), both halves > 0, ex-crash > 0 with t >= 2, and better than the control (the same
decision and hold with no bias condition).

**Multiple testing.** 25 rules in 14 candidates; about 0.6 chance passes expected at t >= 2.

**Second stage.** 0DTE options on SPY/QQQ, for passers only.

**Excluded as dead families:** opening range, VWAP, lead-lag, sweeps, first hour, lunch, sector,
and macro-event straddles (event desk).

**Data.**
- Options data comes from QuantConnect (QC) measurement algorithms, with no orders, logging
  aggregates only, the way `qc/ev_index_events.py` does:
  - SPY/QQQ option minute trades and quotes, plus daily open interest
  - CBOE VIX and VIX9D at the daily close
- Equity minute bars from QC or Alpaca.
- Four algorithms: flow (C1, C9, C13, C14); chain state (C2-C7); VIX (C8); profile and auction
  (C10, C11). C12 runs on the scalp table.

**Thresholds.** Every cut-off is a percentile of the signal's own discovery distribution, fixed now.

| # | Candidate | Bias / signal (known at T) | Rule(s) | n rules |
|---|---|---|---|---|
| C1 | 0DTE flow aggression | SPY/QQQ 0DTE trades signed at ask vs bid, x delta = net customer delta bought, last 30 min | top / bottom decile -> follow, m30 and m60 | 2 |
| C2 | Dealer gamma regime | Net GEX at the prior close (OI x gamma; calls +, puts -, the usual dealer-short-customer assumption) | GEX > 0: fade a 30-min move >= p70 (m30); GEX < 0: follow it | 2 |
| C3 | Gamma flip zone | Price below the gamma-flip level at 10:30 | 30-min move >= p70 -> follow, m60 | 1 |
| C4 | Pinning | At 15:00, largest-OI strike for that day's expiry within 0.5 ATR | toward the strike, to the close | 1 |
| C5 | Charm drift | GEX > 0 day | long 15:00 -> close | 1 |
| C6 | Implied vs realized so far | At 12:00, remaining 0DTE ATM straddle / realized range so far | top tercile: follow the open -> 12:00 move to close; bottom tercile: fade it | 2 |
| C7 | Skew shift | Change from the open in 0/1DTE 25-delta put IV minus call IV, at 10:30 and 13:00 | steepening top decile -> short m60; flattening bottom decile -> long m60 | 2 |
| C8 | VIX9D / VIX | Prior-close ratio | > 1 (inverted): follow the 10:30 move to close; < 0.9: fade it | 2 |
| C9 | P/C volume (Noah's) | SPY/QQQ chain P/C cumulative to 10:30 vs its 20-day same-time median; prior-day P/C | top tercile -> long m60, bottom -> short m60 (contrarian); prior-day P/C tercile -> open -> close | 3 |
| C10 | Fixed-range volume profile (Noah's) | Primary anchor: prior session POC / VAH / VAL (70% value area). Secondary: last 5 sessions; last 1-ATR swing pivot | VAL touch 10:00-15:00 -> long, target POC, stop 0.25 ATR below VAL (VAH mirror): levels only, levels + C9 bias, then the 2 secondary anchors | 4 |
| C11 | Auction acceptance / rejection | Open outside prior value; time back inside value by 10:30 | >= 30 of 60 min back inside (rejection) -> toward the far edge of value, to close; outside >= 45 min (acceptance) -> follow, to close | 2 |
| C12 | Opex gamma roll-off (own) | Session after monthly opex | follow a 30-min move >= p70, m30 | 1 |
| C13 | 0DTE frenzy (own) | 0DTE share of SPY option volume by 11:00, top decile | follow the 11:00 trend to close | 1 |
| C14 | SPY vs QQQ P/C divergence (own) | QQQ P/C minus SPY P/C at 10:30, top / bottom decile | short / long MNQ vs MES (pair), m60 | 1 |

**C10 combined.** Levels + bias passes only if it beats both levels alone and the C9 bias alone.

**Risks and limits.**
- GEX sign uses the standard dealer-positioning assumption, which is not observed.
- QC option minute data is heavy, so algorithms may need to run month by month.
- Path rules (C10 targets and stops) are simulated on 1-minute bars, conservatively: if a bar
  touches both the stop and the target, the stop counts.
