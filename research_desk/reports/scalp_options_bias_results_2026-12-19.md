# Intraday desk: options-bias scalp screen, results (pre-registration: scalp_options_bias_prereg_2026-12-19.md)

## Flow algorithm: C1, C9, C13, C14

QC run 50534666064 (`qc/scalp_flow.py`). Verdicts were computed inside QC by
`research_desk/scalp_flow_stats.py` and read from the runtime statistics in
`reports/qc/2026-12-19-scalp_flow.json`.

- **Data:** 748 rows over 374 sessions, 2024-01-02..2025-06-30, SPY/QQQ as MES/MNQ proxies.
- **Costs:** net of `MICRO_COST_BPS` (0.9 / 0.5 bps round trip; 1.4 for the C14 pair).
- **Gate:** n >= 30, t_day >= 2, both halves > 0, ex-crash > 0 with t >= 2, beats control.
- **Power:** every rule cleared n >= 30, so none was dropped as underpowered.
- **C1 caveat:** C1 is "minute-bar aggression": a trade bar's close against the minute's quote mid,
  weighted by volume x delta. It is not customer flow.
- **Not analysed:** the partial log of the earlier run 50530211701 (395 rows).

| Rule | n | net bps | t_day | halves | ex-crash (t) | control | verdict |
|---|---|---|---|---|---|---|---|
| C1a aggression tail -> follow, m30 | 746 | -1.6 | -0.70 | -1.3 / -2.1 | -0.6 (0.09) | -0.7 | fail |
| C1b aggression tail -> follow, m60 | 586 | -1.8 | -0.76 | -1.4 / -2.3 | -0.2 (0.30) | -0.3 | fail |
| C9a 10:30 P/C ratio top tercile -> long, m60 | 243 | -3.2 | -0.97 | -2.0 / -4.2 | +0.1 (-0.07) | -1.0 | fail |
| C9b 10:30 P/C ratio bottom tercile -> short, m60 | 243 | -1.7 | -1.16 | -1.3 / -2.1 | -1.8 (-1.14) | -0.4 | fail |
| C9c prior-day P/C tercile (top long, bottom short), open->close | 498 | +10.0 | 1.30 | +10.8 / +9.1 | +8.3 (1.41) | +2.0 | fail (t) |
| C13 0DTE share top decile -> follow 11:00 trend, close | 75 | -2.0 | -0.50 | +8.8 / -2.8 | +15.7 (1.95) | 0.0 | fail |
| C14 QQQ-SPY P/C tail -> MNQ vs MES pair, m60 | 76 | -2.2 | -1.41 | -1.0 / -3.8 | -3.4 (-1.94) | 0.0 | fail |

### Reading

- **Intraday flow:** customer-side aggression on 0DTE minute bars has no follow-through over 30-60
  minutes. Neither does the 10:30 put/call ratio, in either direction.
- **Best lean, C9c:** the prior day's whole-chain put/call ratio, read contrarian, sets the next
  day's open-to-close at +10 bps, steady in both halves and without the crash. But it is a daily
  bias with t 1.30, below the gate.
- **Count:** 7 of the 25 pre-registered rules are now spent. All are discovery only; none goes to
  validation.

## Chain algorithm: C2-C8

Smoke run 50538330594 (2024-01..02) found a calendar bug. CBOE daily data arrives on weekends, so a
weekend day was taken as "the prior session", which bent Monday's time-to-expiry and so the gamma
check (16 rows flagged). Fixed before the full run: the prior session now has to have had
regular-session bars. No GEX result has been read.
