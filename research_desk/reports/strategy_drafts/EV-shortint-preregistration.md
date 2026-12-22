# Event desk: FINRA short interest. Plan, data check, power (2026-12-22). DRAFT, no returns computed.

Head of desk, 2026-12-22: new data, free sources only. Short side via put debit spreads, squeeze
side via call debit spreads, on liquid names with options.

## Data and timing (verified, tested)

- **Source.** `catalysts/ev_shortint.csv.gz`: FINRA equity short interest, 173,872 rows, 2,499
  symbols. Built by `edgar_events.shortint_flags`, with ev_dtc = short / ADV and the change %.
- **FINRA's published schedule** (finra.org short-interest reporting dates, read 2026-12-22):
  publication = settlement + 7 business days, across New Year, Juneteenth and Christmas. Reports
  are due at 6:00 p.m. ET two business days after settlement.
- **The loader** stamps settlement + 8 business days at 23:00 ET (US federal calendar). It is
  never earlier than FINRA's publication evening, and at most one business day later.
  - Test: `test_shortint_is_never_usable_before_finra_publishes_it`.
  - It is red with the lag cut to 6 (early) and red with the lag at 10 (late). It is green at 8.
- **Entry:** the close of the first session after the stamp. The data has been public since the
  previous evening, so this is conservative by up to one session.
- **Prior related screens** (not this anomaly; all conditioned on gap days): scalp SQ1, gap-up
  with top-decile days-to-cover, +31 bps, t 1.30; the event-desk squeeze test (dead end). There is
  no verdict on the cross-sectional decile anomaly.

## Power (counts only)

Universe: the tight set (prior close ≥ $20, prior ADV20 ≥ $50M; the desk's proxy for tight weekly
options) on the entry session, with a FINRA row for that settlement.

- 36 FINRA periods with entries from 2024-01-02 to 2025-06-12. The 10-session hold ends by
  2025-06-30.
- 445–467 names per period (median 458).
- Top decile: about 46 names per period, **1,667 stock-periods**.
- **Effective sample: 36 periods.** The signal is one cross-sectional portfolio per period, and
  the holds barely overlap. t is clustered by entry date, so it rests on 36 points.

## Proposed pre-registration (for approval before any return is read)

**Return.**
- Stock-level: `xout_dclose_d10`, entry close → close 10 sessions later.
- Taken as the excess over the equal-weight universe of that period (SPY cancels).
- Cost: the desk's 10 bps.
- The period's portfolio is the equal-weight average over its decile.

| id | Claim | Side |
|---|---|---|
| **P1 (primary, published: Boehmer, Huszar & Jordan style)** | top-decile days-to-cover underperforms the universe over 10 sessions | short (put debit spread) |
| T1 (tweak 1, the published change version) | top-decile SI change % (largest increases) underperforms | short |
| T2 (tweak 2, squeeze) | top-decile days-to-cover AND pre_ret20 > 0 (shorts underwater) outperforms | long (call debit spread) |

**Bar (discovery).** t_day ≥ 2 (P1) and both halves > 0. Ex-crash > 0, with the 2025-03..04
periods dropped. If P1 fails, a tweak needs t ≥ 3.

**Then.** Only a stock-level pass gets a vehicle. The put / call debit spread is priced on QC with
realistic fills (v1 fill levels, the bar read at 10% of the spread). Validation is the head of
desk's dispatch.

**Not used.**
- % of float: no free point-in-time float.
- % of shares outstanding from SEC dei (`sec_shares.csv`) could stand in. It is not proposed, to
  keep within 2 tweaks.

**Prior.** The anomaly is well documented and has decayed since publication. In liquid large caps
over 36 periods I expect t ≈ 1, and the vehicle to cost more than the edge.
