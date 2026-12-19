# Intraday desk: non-equity futures event screen, results

Pre-registration: `futures_events_prereg_2026-12-19.md`, approved 2026-12-19.

- **Window:** discovery 2024-01-02..2025-06-30 only.
- **Verdicts:** computed inside QC by `research_desk/futures_event_stats.py`, read from the
  runtime statistics in `reports/qc/2026-12-19-fut_*.json`.
- **Costs:** net of `config.FUTURES_EVENT_COST_BPS`.
- **Gate:** n >= 30, t_day >= 2, both halves > 0, ex-crash > 0 with t >= 2, beats control.
- **Power:** every rule cleared n >= 30. F1 (FX month-end fix) was dropped before any run.

| Rule | QC run | n | net bps | gross | t_day | halves | ex-crash (t) | control (n) | verdict |
|---|---|---|---|---|---|---|---|---|---|
| T1 short ZN into a coupon-auction cluster | 50544666102 | 54 | +3.3 | +5.0 | 0.45 | +7.6 / -0.5 | +3.0 (0.39) | -3.2 (196) | fail |
| T2 long ZN the day after | 50544666102 | 54 | -5.5 | -3.8 | -1.17 | -6.2 / -4.9 | -5.9 (-1.24) | -0.2 (196) | fail |
| E1 EIA crude: follow the 10:30-10:35 move to 11:30 (MCL) | 50544777784 | 65 | **+16.5** | +19.7 | **1.98** | +23.5 / +10.1 | +18.2 (2.00) | +2.9 (225) | fail, on t alone (1.98 < 2) |
| E2 the mirror (fade) | 50544777784 | 65 | -22.9 | -19.7 | -2.74 | -29.9 / -16.5 | -24.6 (-2.70) | -9.3 (225) | fail |
| N1 EIA gas storage: follow the 10:30-10:35 move to 11:30 (NG) | 50544777784 | 60 | -16.5 | -12.3 | -1.06 | +3.1 / -34.8 | -10.1 (-0.61) | -0.2 (220) | fail |
| G1 short MGC 30 min into the LBMA 15:00 London auction | 50544889322 | 377 | +0.4 | +1.3 | 0.28 | -1.0 / +1.6 | +0.2 (0.19) | -0.4 (377) | fail |
| R1 GSCI roll: short front / long second CL, roll days | 50544999386 | 90 | -3.6 | -2.9 | -2.07 | -4.3 / -3.0 | -3.5 (-1.89) | -1.0 (277) | fail (a loser) |

## Context, not gates (head of desk)

- **T1 by cluster:** clusters with a 10y or 30y auction: n=18, +18.7, t 1.18. Others: n=36, -4.5,
  t -0.64. The concession appears only in the long-duration weeks, on 18 events, with T2's recovery
  leg negative in both groups.
- **ZN vehicle:** not checked, because T1 and T2 failed.
- **R1 spread bid-ask:** median front + second bid-ask on roll days at 14:30 ET is 2.93 bps (n=90),
  against the assumed 2 x 1.8 = 3.6 bps round trip; the cost assumption holds. 19 rows were skipped
  where the prior day's front had left the chain.
- **Data checks:** ZN 403 closes, 0 clusters unmatched. EIA: 65 crude days, 61 gas days, 232 control
  days, 11 holiday weeks excluded. Gold: 0 days with missing bars.

## Reading

- **E1 is the closest miss of the whole program.** Following the first 5 minutes after the crude
  inventory release, through 11:30, made +16.5 bps a trade after micro cost. It is positive in both
  halves and without the crash, and well above its control (+2.9). The fade (E2) loses
  symmetrically, which is the same fact seen from the other side.
- **E1 still fails.** The gate is t >= 2, so it fails at 1.98. It is one of 7 pre-registered rules
  (166 scans in all). It is not a node and does not go to validation without a head-of-desk
  decision. Lowering the bar after seeing the number is the move the gates exist to prevent.
- **R1 is reversed from the hypothesis.** The front outperformed the second during the roll window
  (t -2.07). Under the desk's rule, a loser is not flipped.

Scans 159 -> 166.

## E1v: the one validation test (head of desk, 2026-12-19)

- **Verdict:** E1 is recorded as a discovery FAIL (t 1.98).
- **E1v:** E1 frozen exactly, run once on VALIDATION 2025-07-01..2025-12-31 only, with the holdout
  untouched.
- **File:** `qc/fut_eia_val.py`. Dates are hard-coded, there is no discovery path, and the verdict
  goes to runtime statistics.
- **Bar, one-sided:** n >= 20, net > 0, t_day >= 1.7, and beats the same-clock control.
- **Outcomes:** a fail closes E1 for good; a pass earns a paper / holdout look only.
- **Dispatch:** by the head of desk, once. It counts as 1 test in the tally (scans 166 -> 167).
