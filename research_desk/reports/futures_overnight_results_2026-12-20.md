# Intraday desk: futures overnight / pre-market and published intraday methods, results

Pre-registration: `futures_overnight_prereg_2026-12-20.md` (approved, with the published-methods
addendum and the P1 gap-adjusted bands).

- **Run:** QC 50595136864 (`qc/fut_overnight.py`). Verdicts computed inside QC by
  `futures_event_stats.py`, read from `reports/qc/2026-12-20-fut_overnight.json`.
- **Window and cost:** discovery 2024-01-02..2025-06-30, MES/MNQ at micro cost.
- **GEX:** 415 sessions computed, 2 flagged by gamma_quality and left out of P4b (counts:
  p4b_no_gex = 2).
- **Power:** every rule cleared n >= 30.

| Rule | n | net bps | gross | t_day | halves | ex-crash (t) | control (n) | verdict |
|---|---|---|---|---|---|---|---|---|
| O1a follow the 08:30-08:35 move to 09:25 (release days) | 53 | -3.1 | -2.2 | -1.05 | -4.8 / -1.5 | -2.1 (-0.71) | +0.7 (316) | fail |
| O1b fade it | 53 | +1.3 | +2.2 | 0.44 | +3.0 / -0.3 | +0.3 (0.11) | -2.5 (316) | fail |
| O4 ZN 08:30-08:35 sign -> MES 09:30-10:30 | 53 | -0.7 | +0.2 | -0.10 | -3.9 / +2.1 | +1.4 (0.20) | -3.0 (285) | fail |
| O2a after a top-quintile US day, Europe follows Asia | 79 | +7.0 | +7.9 | 1.12 | +4.8 / +8.1 | +1.2 (0.31) | +2.0 (291) | fail (t; crash-driven) |
| O2b Europe reverses Asia | 79 | -8.8 | -7.9 | -1.41 | -6.6 / -9.9 | -3.0 (-0.80) | -3.8 (291) | fail |
| O3 fade a top-decile US day 16:00-16:59 | 41 | -3.3 | -2.4 | -0.49 | -13.6 / +1.5 | -7.1 (-1.68) | -0.2 (332) | fail |
| O5 long 18:00 -> 09:25 (overnight premium) | 386 | +2.6 | +3.5 | 0.88 | +3.3 / +1.8 | +5.3 (1.92) | US session +1.7 (374) | fail (t) |
| P1 noise-boundary breakout (Zarattini et al.; brief spec, gap-adjusted) | 230 | +3.3 | +4.7 | 0.97 | +1.0 / +5.6 | +1.5 (0.52) | +2.2 (374) | fail (t) |
| P2 same-half-hour sign over 40 sessions (Heston et al., index adaptation) | 9684 | -1.5 | -0.8 | **-3.73** | -0.9 / -2.0 | -1.3 (-4.29) | -0.6 (9684) | fail (it reverses) |
| P3a long 02:00 -> 04:00 ET (Boyarchenko et al.) | 386 | -0.0 | +0.9 | -0.02 | -1.1 / +0.9 | +0.2 (0.25) | -1.0 (386) | fail |
| P3b the same after a bottom-tercile US session | 133 | +1.6 | +2.5 | 0.58 | +0.8 / +2.2 | +1.9 (0.97) | -1.1 (241) | fail |
| P4a sign(prior close -> 15:30) -> 15:30-16:00 (Baltussen et al.) | 360 | -3.5 | -2.6 | **-2.49** | -3.8 / -3.2 | -3.1 (-2.35) | -0.3 (360) | fail (it reverses) |
| P4b the same on SPY GEX < 0 days | 148 | -6.0 | -5.1 | **-2.20** | -8.5 / -4.2 | -6.0 (-2.23) | -1.7 (210) | fail (reverses, more so) |

## Reading

- **The published methods do not hold on MES in 2024-25.**
  - Baltussen et al.'s last-half-hour momentum shows the opposite sign (gross -2.6, t -2.49).
    It is more negative on negative-GEX days, not stronger.
  - Heston et al.'s same-half-hour periodicity, applied to the index, reverses slightly at very
    large n. The effect was documented in individual stocks.
  - The Boyarchenko et al. drift around the European open is about zero (P3a), and only mildly
    positive after selloffs (P3b, +2.5 gross, t 0.58).
- **P1, the noise-boundary breakout:** +4.7 bps gross per trading day with trades (230 days), t
  0.97. That is below the gate, and the spec is the brief's, not verified against the paper's
  methods section.
- **The rest:** O2a (+7.9 gross) is crash-driven. O5's overnight premium (+3.5 gross, ex-crash t
  1.92) is the steadiest positive, but below the gate.
- **The losers are not reversed:** P2, P4a and P4b clear |t| > 2 only as losers. Under the desk's
  rule they are not flipped; with 180 scans a few |t| > 2 are expected.
- **Tweaks:** none were pre-registered. Any tweak to these failed published versions would need
  t >= 3.

Scans 167 -> 180.
