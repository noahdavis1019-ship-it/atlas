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

---

# v2 (2026-12-19, after the coordinator's direction): conditioned 0DTE structures

v1 above ran and failed (`reports/qc_verdicts.md`, 2026-12-19). Its unconditional cells are now
the **controls**. Every v2 test is a structure placed for a stated reason that the range should
hold, or break, using only facts known at entry.

**Already seen, disclosed.** v1 measured these on discovery:

- the 24 unconditional SPY cells;
- range-ratio and VIX median splits (SPY IFLY, held to 15:55, 3 entry times);
- IFLY 14:00 on event days.

These are not re-proposed. "Move already spent" is the high range-ratio side. It is excluded
because v1 measured it, and at 14:00 it went the other way: the low side was better, with
t_vs_uncond 1.42.

## Shared definitions: `research_desk/levels.py`, agreed with the intraday desk before coding

All of these are known at entry. Open interest is the latest value QC holds at 09:30, which is
the prior day's end-of-day OI published that morning.

- **Gamma.** Black-Scholes, rate 0, with IV solved from each contract's prior-close mid. Gamma
  times S·σ√T is fixed by the price, so the year-fraction convention does not change GEX.
- **Net GEX.** Σ OI × Γ × 100 × S² × 0.01, with calls counted + and puts −: dollars per 1%
  move, under the standard customers-long / dealers-short assumption, which is not observed.
  Contracts included: expiries ≤ 7 calendar days, strikes within ±5% of spot. That is a
  truncation, written down here.
  - **Regime:** + when net GEX at the prior close is > 0.
- **Gamma flip.** The nearest level to spot in [0.95 S, 1.05 S], on a 0.1% grid, where net GEX
  recomputed at that level (each contract's IV held) crosses zero. If none exists, record "no flip".
- **Max-OI strike, call wall, put wall.** Computed over contracts expiring that day, using
  call + put OI.
  - Call wall: the call strike with the largest OI above spot.
  - Put wall: the put strike with the largest OI below spot.
- **Value area (prior regular session, 1-minute bars).**
  - Each bar's volume goes to the bin holding (H + L + C) / 3.
  - Bin width is 0.05% of the prior close.
  - POC is the largest bin.
  - The value area grows from the POC, adding the larger adjacent bin, until it holds ≥ 70% of
    volume. VAH and VAL are its edges.

## Underlyings

- **SPY, QQQ, IWM:** same-day expiry. A day without one is skipped and counted.
- **Single names:** AAPL, MSFT, NVDA, TSLA, AMZN, META, with 1–5 DTE (below).
- **Wings scale with price:**
  - IFLY wings: the strike nearest ±1.0% of spot. For SPY at 500 that is v1's $5.
  - IC wings: 0.6% beyond each short.
- **Tradeability:**
  - Index ETFs: v1's rule (a quote on every leg, spread ≤ $0.05).
  - Single names: spread ≤ max($0.05, 10% of mid).

## Tests

Entries at 12:00 and 14:00 hold to 15:55, unless noted. Fills and returns are as in v1. The bar
is read at f = 0.10.

| id | Reason the range holds or breaks | Structure | Trade only when | Control (same days, same entry) |
|---|---|---|---|---|
| RS-G | Dealers long gamma hedge against moves | IFLY at the ATM strike | GEX regime + | IFLY on all days; GEX − days reported as the contrast |
| RS-P | Pin toward heavy expiring OI | IFLY centred on the max-OI strike | max-OI strike within 0.5 × IM of spot | ATM IFLY on the same days |
| RS-W | Hedging flows defend the walls | IC, shorts at the call wall / put wall | both walls 0.5–2.0 × IM from spot | IC1 (±1 × IM) on the same days |
| RS-V | Accepted value rotates inside it | IC, shorts at the first strikes outside the prior VAH / VAL | spot inside the prior value area at entry; both edges 0.5–2.0 × IM away | IC1 on the same days |
| RS-I | Rich implied vs recent realized: the variance premium is larger | IFLY at ATM | IM / RV20 ≥ 2023 p67, where RV20 = median \|S(15:55) − S(entry)\| over the prior 20 sessions, same entry time | IFLY on all days |
| BO-G | Dealers short gamma amplify moves | long ATM straddle, entry 10:00 | GEX regime − | long straddle on all days |
| BO-V | Auction acceptance: price leaves value and trends | debit spread away from value (long ATM, short at 1 × IM), entry 10:00 | spot outside the prior value area at 10:00 | the same debit spread pointed by the 09:30–10:00 move's sign, on all days |

Index family: RS × 2 entries × 3 underlyings (30 cells), plus BO × 3 underlyings (6 cells) = **36 cells**.

**Single names (1–5 DTE).**
- Structures: RS-P and RS-W only.
- Entry: Thursday 14:00, into that week's Friday expiry. Exit: Friday 15:55.
- Weeks with a scheduled 2.02 filing for that name (`catalysts/earnings_202.csv`) are skipped.
- The six names are pooled per structure, with t clustered by week: 2 cells, plus their controls.

**Primary cell:** RS-G, SPY, 14:00. This is the coordinator's first reason, and the cell closest
to v1's lead. Its bar is t ≥ 2.

**Every other cell (37):** t ≥ 3.

## Bar for every cell (at f = 0.10, non-event discovery days)

- n ≥ 80
- mean > 0
- t_wk at least the cell's bar
- both halves > 0
- ex-crash > 0
- max drawdown reported
- beats its control on the same days, Welch t ≥ 2

2023 is reported as a pre-check and is where the p67 cutoff is set.

## Considered, not tested now

- **Post-event vol crush** (sell after the 08:30 release on CPI/NFP/PCE days): about 50 release
  days in discovery cannot reach n ≥ 80.
- **Dispersion vs index:** it needs single-name IV surfaces every day. Deferred.
- **Charm / opex roll-off:** the intraday desk has these (C5, C12). Not duplicated here.

## Prior

- RS-G and RS-P are the likeliest to show anything. RS-P most, because pinning has a direct
  mechanism on the expiry day.
- RS-W and RS-V will often have no qualifying days at 14:00, since walls sit far from spot.
- BO-G has to beat a control that loses about 15%, so a "pass" there needs care.

## v2.1 amendments (coordinator, 2026-12-19, approving v2)

1. **SPX settle cells, judged on VALIDATION (2025-07-01..2025-12-31) only.** Discovery has been
   seen twice.
   - **H1:** SPXW IFLY entered at 14:00 and held to the PM cash settlement. Wings at ±1% of spot,
     the same as SPY IFLY in v2. Unconditional.
   - **H2:** the same trade, only when the range ratio is at or below the threshold fixed before
     validation. The threshold is **2.983**: the 2023 median of (09:30→entry high − low) / IM at
     14:00, from the v1 SPY run (COND line, `reports/qc/2026-12-19-odte_spy.log.txt.gz`). The
     coordinator's note says "tercile". No tercile was ever fixed; the median is what v1 fixed,
     and it is used unchanged. The ratio has no units, so it carries from SPY to SPX.
   - **Bar:** t_wk ≥ 2 at f = 0.10. H2 must also beat H1 on the same validation days.
   - **Report:** n, both validation halves, the worst week, max drawdown per 1-lot, the quoted
     spread per leg at 14:00, and 2023 SPY (+0.8%, t 0.70) beside the result as the main warning.
   - These cells do not count against the discovery bar. They do count in the tally, which is
     now **40 cells**.
   - **Who runs them.** `research_desk/LOOP.md` says research lanes never read or request
     validation rows; "CI does that, once". This lane will not run them. The head of desk
     decides how the single validation pass is run. It must not happen through a discovery-style
     research loop.
   - **Data.** If QC lacks SPXW 0DTE minute quotes for these dates, H1/H2 stop. SPY is not a
     proxy. Checked first with `qc/spx_smoke.py` (2024-01 data-existence counts only).
2. **QQQ and IWM:** only days with a same-day expiry, reported as n per ticker.
3. **Single names are 1DTE held overnight, and labelled that way.**
   - Each trade's P&L is split into Thursday 14:00→15:55, Thursday 15:55→Friday 09:31 (the
     overnight gap), and Friday 09:31→15:55. All three are reported.
   - A week is skipped if the name has a scheduled 2.02 filing from that Monday through Friday
     before 09:30.
4. **Run order:**
   1. RS-G on SPY at 14:00 (the primary). It is reported as soon as it is in.
   2. The other SPY cells.
   3. QQQ and IWM.
   4. The single names.
   Year by year if QC needs it.
5. **Breakout cells** also report the debit paid as a % of IM at entry, and every cell at all
   three fill levels. A pass that exists only at mid is visible.
6. **GEX data quality (fixed 2026-12-19, before any v2 return was computed).**
   - Snapshots come from QC's daily option universe (`option_chain`):
     - open interest and `implied_volatility` as of the prior close;
     - spot = `underlying_last_price`;
     - t = (expiry − prior trading day) / 365.
   - This IV is QC's, not one we solve from the mid. Solving ~7,800 mids a day is not feasible on
     QC. The intraday desk was told.
   - At 09:35, each session gets the median |market_levels gamma / QC gamma − 1| over the 20
     near-ATM contracts with ≤ 7 days to expiry.
   - **Flag rule:** a session over 2% is flagged.
   - Flagged sessions are excluded from every GEX-conditioned cell: RS-G, BO-G, and the intraday
     desk's C2–C5. They are reported separately.
   - Why a flag and not "post-holiday": on 2024-01-03 the match was within ~0.5% (gex_smoke2);
     on 2024-01-02, after New Year, nothing matched. Mondays and other gaps are not yet checked.
     The flag catches any session where the snapshot is inconsistent, whatever the calendar.
     `qc/gex_smoke3.py` reports which January 2024 sessions it flags. That is a data check, not
     returns.
7. **Narrowing (coordinator, 2026-12-19, declared after the RS-G result and before any other v2
   cell was computed).** This only lowers the test count. The bar is unchanged.
   - **SPY:** the remaining cells (RS-P, RS-W, RS-V, RS-I at 12:00 and 14:00; BO-G and BO-V at
     10:00) run as one algorithm: `qc/odte_v2_spy.py`.
   - **QQQ and IWM:** run only for a mechanism whose SPY cell reaches t_wk ≥ 2 at f = 0.10 and
     beats its control by Welch t ≥ 1.5. Otherwise the cell is recorded as "not run, SPY cell
     failed".
   - **Single names (RS-P, RS-W, 1DTE):** run regardless. They are a different market (weekly
     stock options), not a replicate of SPY.
   - **Snapshot and level details, fixed now:**
     - Pin, walls and max-OI come from the 09:35 snapshot's OI on contracts expiring that day.
     - The value area is the prior session's 1-minute SPY bars, with bin width 0.05% of the close
       before that session.
     - RS-I's RV20 is the median |S(15:55) − S(entry)| over the prior 20 sessions at the same
       entry time. All sessions count; event days are not dropped.
     - The p67 cut is taken over 2023 sessions at that entry time.
     - The RS-P / RS-W / RS-V controls are restricted to the days the test cell trades.
     - BO-G and its control use unflagged days only.
