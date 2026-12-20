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
