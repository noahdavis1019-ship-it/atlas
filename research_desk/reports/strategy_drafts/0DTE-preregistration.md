# Event desk: SPY 0DTE short-premium pre-registration (2026-12-19)

This direction comes from Noah through the coordinator on 2026-12-19. It is written before any
code or data. Nothing below may change after the first look at the data. A change is a new,
separately counted test.

**Lead.** In test 2 (`reports/qc/2026-12-18-ev_index_events.json`), the short iron fly on
ordinary afternoons (13:30→15:55, 0DTE) made +3.3% on risk, t_day 1.28, n=306, at fills of 25%
of the spread. The long straddle on the same afternoons lost −14.7%, t −3.92. Noah thinks those
fill costs are inflated. Part 0 measures that directly.

## Common rules

- **Underlying.** SPY options expiring the same day. Daily SPY expiries exist from 2022-11, so
  every session from 2023 onward has one. Minute bid/ask quotes come from QC chains.
  QQQ and SPX are not tested here. SPX is a replication only if SPY passes.
- **Windows.**
  - 2023 is a labelled pre-check. It is also where the conditioning thresholds in part 3 are set.
  - Discovery is 2024-01-02..2025-06-30.
  - The backtest ends 2025-06-30. The coordinator wrote "2023–2026", but 2025-07 onward is the
    desk's validation and holdout, used once each, and only after `review --approve`.
- **Event days.** CPI, NFP, PCE and FOMC days come from `catalysts/macro_calendar.csv`. They are
  excluded from every cell, and reported once as a separate flagged cell on the primary
  structure. Opex days stay in.
- **Fills.** There are three fill levels, all reported:
  - f = 0: at the mid.
  - f = 0.10: buy at mid + 10% of the spread, sell at mid − 10%.
  - f = 0.25: the same at 25%.
  - The level applies to every leg, both at entry and at exit.
  - Commission is $0.65 per contract per side. There is no exit commission when a leg is left to
    expire, which only happens in the expiry sensitivity below.
- **Tradeability.** Skip a trade if any leg has no bid or ask at entry, or any leg's spread is
  wider than $0.05. Skips are counted by reason.
- **Monitoring.** The structure is marked at mid every minute from entry to 15:55. A triggered
  target or stop exits at that minute's quotes, using the fill level.
- **Return.** P&L divided by max risk, for a 1-lot.
  - IC and iron fly: max risk = wider wing − credit.
  - BWB: max risk = (wide wing − narrow wing) − credit.
  - Dollar P&L per 1-lot is also reported.
- **Drawdown.** The cumulative dollar P&L of the 1-lot series. Max drawdown is reported in
  dollars and in units of median max risk. No threshold is set now. It is read as a number.
- **Statistics.**
  - t is clustered by calendar week.
  - Halves: 2024-01..2024-09 and 2024-10..2025-06.
  - Ex-crash drops 2025-03-01..04-30.
  - Hit rate and median are also reported.
- **Quoted spread.** For each entry time, report the median quoted spread per leg type (ATM
  short, wing) in 2023 and in discovery. This tests Noah's claim about costs directly.

## Part 0: what fills does the bar use?

Each strategy cell is reported at f = 0, 0.10 and 0.25. **The bar is read at f = 0.10.** A cell
that passes only at mid is reported as "works only at mid". Noah will not get mid on four legs.

## Parts 1 and 2: structures, strikes, exits

IM is the implied move: ATM straddle mid at entry, using the strike nearest spot.

| id | structure | short strikes | wings |
|---|---|---|---|
| IFLY | short iron butterfly | call + put at the ATM strike | ±$5 |
| IC1 | short iron condor | nearest strikes at spot ± 1.0 × IM | $3 beyond each short |
| ICD | short iron condor | strikes nearest delta 0.15 (call) / −0.15 (put), Black-Scholes on the mid | $3 beyond each short |
| BWB | put broken-wing butterfly, entered for a credit | 2 short puts at the strike nearest spot − 0.5 × IM | long put $2 above, long put $4 below |

Strikes are SPY's $1 grid. "Nearest" ties go away from spot.

Variants of each structure:

- **Entry time:** 10:00, 12:00 or 14:00 ET.
- **Exit rule:**
  - **T:** hold to 15:55.
  - **PS:** take profit at 50% of the entry credit, stop when the structure's cost to close
    reaches 2× the credit, otherwise 15:55.

That is 4 structures × 3 entry times × 2 exits = **24 strategy cells**.

- **Primary cell:** IFLY, 14:00, exit T. It is closest to the lead control. Its bar is t ≥ 2.
- **The other 23 cells are secondary.** Their bar is t ≥ 3, roughly a Bonferroni correction for
  24 cells. No secondary cell may be promoted to primary after the look.
- **Expiry sensitivity (primary cell only):** hold to expiry, settled at intrinsic on SPY's
  16:00 close, with no exit cost.

## Part 3: conditioning (primary structure IFLY, exit T, each entry time)

Only facts known at entry are used. The thresholds are the 2023 medians, fixed before
discovery is read and written into the results.

- **Range ratio** = (high − low of SPY from 09:30 to entry) / IM at entry. Low vs high.
- **VIX** at entry, from QC's CBOE VIX index. Low vs high.

That is 2 conditions × 2 sides × 3 entry times = 12 conditioning cells, each with a bar of t ≥ 3.

A conditioning cell also has to beat its own unconditional cell (same structure, entry and
exit). The difference must have t ≥ 2. Otherwise it is only the variance premium again.

## The bar (from the coordinator)

All of these are read at f = 0.10, on non-event discovery days:

- n ≥ 80 days
- mean return on risk > 0
- t_week ≥ 2 for the primary cell, ≥ 3 for any other cell
- both halves > 0
- ex-crash > 0
- max drawdown reported on a defined-risk basis

2023 is reported beside discovery. It is not part of the bar.

## Prior

- The short fly makes money at mid and loses most of it at 25% of the spread: the lead was t 1.28.
- SPY 0DTE ATM spreads are usually $0.01–0.02, so f = 0.10 may cost little.
- The wings and the BWB's longs are where spread matters.
- I expect the primary cell to land near t ≈ 1–1.5 at f = 0.10.
- I expect the PS exit to look better on hit rate and worse on mean.

## What would kill it

The primary fails the bar at f = 0.10 and no secondary cell clears t ≥ 3. Then the 0DTE
short-premium line is closed for SPY, and SPX is not tried.
