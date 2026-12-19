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

QC run 50538944086 (`qc/scalp_chain.py`), with verdicts computed in QC by
`research_desk/scalp_chain_stats.py`, read from `reports/qc/2026-12-19-scalp_chain.json`.

- **Data:** 748 rows over 374 sessions, 2024-01-02..2025-06-30.
- **Costs:** micro.
- **Shared definitions:** market_levels, with the snapshot from QC's daily option universe as of
  the prior close.
- **GEX data-quality flag:** 2 sessions left out of C2-C5. One is the first session (no prior
  snapshot); the other failed the gamma check (QC counts: gex_flagged=1, no_prior_session=2 rows).
- **Smoke run fix:** CBOE data arrives on weekends, so a weekend day had been taken as "the prior
  session". The prior session now has to have regular-session bars. Before the fix, 9 of 41 smoke
  sessions were flagged; after it, 1.
- **Power:** every rule cleared n >= 30. C12 was dropped before any run as underpowered (about 18
  post-opex sessions).

| Rule | n | net bps | t_day | halves | ex-crash (t) | control | verdict |
|---|---|---|---|---|---|---|---|
| C2a GEX > 0: fade a 30-min move >= p70, m30 | 510 | -1.7 | -2.18 | -2.4 / -1.3 | -1.8 (-2.23) | -0.9 | fail |
| C2b GEX < 0: follow a 30-min move >= p70, m30 | 606 | -1.1 | 0.39 | +2.3 / -3.3 | +0.6 (0.99) | -0.4 | fail |
| C3 below the gamma flip at 10:30, strong move -> follow, m60 | 106 | -0.9 | -0.14 | +4.3 / -3.9 | -1.7 | -1.1 | fail |
| C4 max-OI strike within 0.5 ATR at 15:00 -> toward it, close | 124 | -5.7 | -1.26 | -2.7 / -8.4 | -2.5 | -3.3 | fail |
| C5 GEX > 0 -> long 15:00-close | 433 | -0.8 | -0.35 | +0.6 / -2.2 | -1.2 | -0.7 | fail |
| C6a implied / realized top tercile at 12:00 -> follow, close | 247 | +14.4 | 1.66 | +10.9 / +18.4 | +1.8 (0.69) | +5.3 | fail (t, crash-driven) |
| C6b implied / realized bottom tercile -> fade, close | 249 | +0.7 | 0.10 | +10.3 / -5.6 | +3.6 | -6.7 | fail |
| C7a skew change 09:45->10:30 tails (steepening short), m60 | 150 | -0.8 | -0.24 | -3.1 / +0.7 | -1.3 | 0.0 | fail |
| C7b skew change 09:45->13:00 tails, m60 | 149 | +2.7 | 0.82 | +0.9 / +3.9 | -0.6 | 0.0 | fail |
| C8a VIX9D/VIX > 1 (prior close) -> follow the 10:30 move, close | 204 | +11.0 | 0.79 | +10.3 / +11.7 | +7.8 (0.94) | +7.1 | fail |
| C8b VIX9D/VIX < 0.9 -> fade the 10:30 move, close | 250 | -5.6 | -1.15 | -14.2 / +0.3 | -5.6 | -8.5 | fail |

### Reading

- **Dealer gamma (C2a).** The dealer-gamma story fails in its own terms. On positive-GEX days,
  fading strong 30-minute moves loses (t -2.18), the opposite of dealers damping moves. On
  negative-GEX days, following them is flat.
- **Pins and walls (C4).** The max-OI pin into the close is negative.
- **Skew shifts (C7).** No lead.
- **Implied above realized at noon (C6a).** Momentum to the close is the best number, but it comes
  from the 2025 crash.
- **Count.** 18 of the 25 pre-registered rules are now spent (7 flow + 11 chain). C10/C11 (6 rules)
  run next.

## Profile / auction algorithm: C10, C11

QC run 50541394732 (`qc/scalp_profile.py`), with verdicts computed in QC by
`research_desk/scalp_profile_stats.py`.

- **Data:** 718 day rows over 359 sessions (the first 15 sessions warm up the ATR) and 1,415
  simulated level setups.
- **Rules:** shared `market_levels.value_area` levels. A touch enters at the next bar's open, with
  the POC as target and a stop 0.25 ATR beyond the level. A bar that reaches both counts as the
  stop, and a gap through the stop fills at the bar's open.
- **Costs:** micro.
- **Bias:** the prior-day put/call ratio, contrarian terciles, computed in the algorithm as
  `scalp_flow` does. The smoke run showed the flow run's ObjectStore rows were not visible to a new
  QC project. Bias alone here is +9.9 bps a day, against C9c's +10.0 in the flow screen, so the two
  P/C computations agree.

| Rule | n | net bps | t_day | halves | ex-crash (t) | must beat | verdict |
|---|---|---|---|---|---|---|---|
| C10a prior-session value levels only (touch -> POC) | 601 | +1.7 | 0.26 | -3.2 / +5.9 | +0.5 (-1.12) | 10:00-close same side -10.8 | fail (t) |
| C10b prior-session levels + P/C bias (PRIMARY) | 211 | +1.6 | 0.68 | -3.5 / +6.0 | -0.4 (-0.62) | levels +1.7, bias +9.9 | fail |
| C10c 5-session levels + P/C bias | 111 | +1.7 | 0.69 | +3.6 / +0.2 | +1.9 (0.43) | levels -1.7, bias +9.9 | fail |
| C10d swing-anchored levels + P/C bias | 142 | +2.2 | 0.99 | +2.2 / +2.1 | +0.2 (0.25) | levels -0.9, bias +9.9 | fail |
| C11a open outside value, rejected by 10:30 -> toward far edge, close | 64 | +11.1 | 0.75 | -29.2 / +42.4 | -11.1 (-0.41) | +8.1 | fail |
| C11b open outside value, accepted by 10:30 -> follow, close | 342 | -8.3 | -1.34 | -2.4 / -13.2 | -2.9 (-0.58) | -9.5 | fail |

### Reading

- **Levels.** Value-area levels carry no edge in this form: about +2 bps a trade, under any anchor.
  Adding the put/call bias does not help either; the combination (+1.6) is worse than the bias
  alone (+9.9 a day). Noah's method, tested as he described it, fails here.
- **Auction.** Neither rejection nor acceptance of prior value pays.

## Batch summary

- **Result:** 25 pre-registered rules. 24 were run, all powered, and none passes. C12 was dropped
  as underpowered before any run.
- **Leans** (none at t >= 2 with stable halves and ex-crash):
  - C9c prior-day P/C contrarian, +10 bps a day, t 1.30. Fixed as a bias input only.
  - C6a implied/realized, crash-driven.
- **The only |t| > 2 was a loser:** C2a, fading on positive-GEX days (t -2.18). Under the head of
  desk's rule it is not reversed; with 159 scans one is expected by chance.
- **Scans:** 135 -> 159.
