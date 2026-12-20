# Intraday desk: futures overnight and pre-market session. Pre-registration, 2026-12-20

**Status:** for head-of-desk review. Only the coverage and clock smokes have run, and they computed
no returns.

**Window and gates.** Discovery 2024-01-02..2025-06-30. Gates unchanged: n >= 30, t_day >= 2,
both halves > 0, ex-crash > 0 with t >= 2, beats the control.

**Vehicle and cost.** MES at `MICRO_COST_BPS` 0.9 bps a round trip. ZN is used only as a signal
(O4).

**Prices and output.** Back-adjusted (BACKWARDS_RATIO), open-interest-mapped fronts. Verdicts
computed in QC by `futures_event_stats.py` and written to runtime statistics.

**Prior work.** A grep of `qc/` and `reports/` finds no directional test of index-futures overnight
or pre-market moves. The only overnight result is the event desk's options straddles
(FLY.ovn.rel); the gap-fade work is single stocks.

**Multiple testing.** 7 rules, about 0.16 chance passes expected.

## Data checks, already run (counts and clocks only, no returns)

- **Coverage** (`qc/fut_overnight_smoke.py`, run 50593587940, 2024-01-02..12):
  - MES and MNQ have 60 bars per hour in every ET hour except 17:00, the CME halt (17:00-18:00 ET).
  - ZN has bars in every hour but 16:00.
- **Clock** (`qc/fut_overnight_smoke2.py`, `qc/fut_clock_smoke3.py`): on 08:30 ET releases
  (NFP 2024-01-05 and 2024-07-05, CPI 2024-01-11), the highest-volume minute starts at:
  - 08:30 for MES, MNQ and GC;
  - **07:30 for ZN, in both January and July**: QC labels ZN minute bars one hour early, a constant
    offset. Every ZN bar time in this screen is read 60 minutes early, and a test pins the offset.
  - CL at 10:30 and NG at 10:30 / 10:42 on their EIA days, so their clocks are ET.
- **Correction to the brief.** CME index futures halt 17:00-18:00 ET, so O3's post-close window is
  16:00-17:00, not 16:00-18:00.
- **Effect on a closed result.** The Treasury screen T1/T2 (run 50544666102) read ZN's "15:00" bar,
  which is 16:00 ET. Its windows were daily close to close, both ends shifted alike and each still
  containing the 13:00 auction. The verdict (fail) stands; the clock note goes into qc_verdicts.

## Power check, before any data

| Family | Events in discovery | Status |
|---|---|---|
| 08:30 releases in macro_calendar.csv (CPI, NFP, PCE, 18 each) | 54 days | powered. Retail sales is not in the calendar, so it is excluded, not added now |
| Large US session: \|MES 09:30-16:00\| top quintile | ~75 days | powered |
| Very large US session: top decile | ~37 days | powered, narrowly |
| Every session (O5) | ~370 days | powered |

## Rules

| # | Mechanism | Rule (MES unless stated) | Control |
|---|---|---|---|
| O1a | Release news is absorbed over the pre-market hour | 08:30 release day: follow the 08:30-08:35 MES move, 08:35 open -> 09:25 open | The same clock on non-release weekdays |
| O1b | ... or the first reaction overshoots | The mirror (fade). Both pre-registered: "follow vs fade" | The same |
| O4 | Rates lead equities on macro news (ZN up = yields down = risk-on) | Release day: side = sign of the ZN 08:30-08:35 move (offset-corrected); MES 09:30 open -> 10:30 open | The same on non-release weekdays |
| O2a | Europe continues Asia's reaction to a big US day | After a top-quintile US session: side = sign of MES 18:00 -> 03:00; trade 03:00 open -> 09:25 open | The same rule after other sessions |
| O2b | ... or reverses it | The mirror (reversal) | The same |
| O3 | Liquidity providers step back after the close, so big days overshoot and give some back | After a top-decile US session: fade that session's direction, 16:00 open -> 16:59 open | The same fade after other sessions |
| O5 (own) | The overnight premium: index returns accrue outside cash hours | Long MES 18:00 open -> next 09:25 open, every session | Long MES 09:30 -> 16:00 on the same sessions (the overnight leg must beat the day leg) |

## Addendum (head of desk, 2026-12-20): published methods, as published, first

**Sources.** Abstract or spec pages only, read 2026-12-20; full papers not read.
- SSRN, Wiley, NBER and ScienceDirect returned HTTP 403.
- The Firecrawl account was out of credits.
- What each rule takes from its source is marked below.

| # | Paper | Spec source read | What the source states | Rule (MES unless stated, micro cost) | Control |
|---|---|---|---|---|---|
| P1 | Zarattini, Aziz & Barbon (2024), "Beat the Market" | concretumgroup.com summary page (the authors' firm). SSRN 4824172 was 403. | Trend-following entries on "abnormal demand and supply imbalances", "dynamic trailing stops"; 2007-2024 Sharpe 1.33. **No parameters on the page.** | **Spec from the head-of-desk brief, NOT verified against the paper:** bands = today's open x (1 +- sigma_k), sigma_k = mean over the prior 14 sessions of \|close at minute k / open - 1\|. Checked at each :00 / :30 from 10:00 to 15:30. Long above the upper band, short below the lower. Trailing stop = the farther of the band and session VWAP, checked at the same times. Flat at the last bar before 16:00. One unit, no volatility sizing (returns per unit notional) | Long 10:00 -> 16:00 every session |
| P2 | Heston, Korajczyk & Sadka (2010), JF 65(4) | ideas.repec.org abstract | Half-hour return continuation at exact multiples of a trading day, lasting at least 40 trading days; cross-section of **individual stocks** | Index adaptation, MES and MNQ pooled: for each of the 13 RTH half-hours, side = sign of that half-hour's mean return over the prior 40 sessions; trade it open -> close | Long every half-hour |
| P3a | Boyarchenko, Larsen & Whelan, "The Overnight Drift" (NY Fed SR 917) | newyorkfed.org abstract | US equity returns are large and positive "during the opening hours of European markets"; no clock times on the page | Long MES 02:00 -> 04:00 ET (the European open is 02:00-03:00 ET with DST) every session | Long 00:00 -> 02:00 ET, the two hours before |
| P3b | same | same | "market selloffs generate robust positive overnight reversals, while reversals following market rallies are much more modest" | As P3a, only after a US session (09:30-16:00) in its bottom return tercile | P3a after the other sessions |
| P4a | Baltussen, Da, Lammers & Martens (2021), JFE 142(1) | ideas.repec.org abstract | "The return during the last 30 minutes before the market close is positively predicted by the return during the rest of the day (from previous market close to the last 30 minutes)"; tied to gamma hedging | Side = sign of MES from the prior 16:00 to 15:30; trade 15:30 -> 16:00 | Long 15:30 -> 16:00 every session |
| P4b | same | same | The abstract links the effect to short-gamma hedging; "stronger when negative" is **not on the page** (head-of-desk hypothesis) | P4a only on sessions with SPY net GEX < 0 (market_levels, QC daily universe at the prior close, gamma_quality-flagged sessions excluded) | P4a on GEX >= 0 sessions |

**Tally and chance.**
- 7 O-rules plus 6 published rules = **13 rules**.
- About 13 x 0.023 = **0.30** chance passes expected at t >= 2.
- No tweaks are pre-registered yet. After the published runs, at most 2 per family, stated before the run; a tweak to a failed published version must clear t >= 3.

**Overlaps.**
- O5 (long 18:00 -> 09:25) contains P3a's window.
- O2a/b are kept beside P3 as the head of desk asked, because they are conditioned on Asia's sign.

**P1 spec update (head of desk, 2026-12-20, before any run).**
- **Change:** the bands are gap-adjusted. Upper = max(open, prior close) x (1 + sigma_k); lower =
  min(open, prior close) x (1 - sigma_k). Unit size.
- **Spec source:** "coordinator recollection of the paper + Concretum summary; not verified against
  the methods section".
- **If the paper turns out different:** the difference is filed next to the verdict, with no re-run
  unless it changes the entry or exit rule.
- **First dispatch:** 50594889272 was cancelled while still pending, before any QC backtest started,
  so no P1 result was ever produced on the old bands.
