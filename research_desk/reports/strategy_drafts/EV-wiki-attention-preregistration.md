# Event desk: retail attention from Wikipedia pageviews. Plan, data check, power (2026-12-22). Approved by the head of desk 2026-12-22; run, results at the end.

Head of desk, 2026-12-22: retail attention from Wikipedia pageviews (free, daily, per article,
generic client name). Published anchor: Da, Engelberg & Gao (2011, JF), "In Search of Attention".
Abnormal Google search volume predicts higher prices over the next 2 weeks and a reversal within
the year, and the effect is stronger in smaller firms. Moat et al. (2013, Sci. Rep.) use Wikipedia
pageviews as a free stand-in for Google search volume.

## Overlap check (done before any data)

- No node, verdict or draft in `reports/qc_verdicts.md`, the trees or `strategy_drafts/` uses
  pageview or search-volume data.
- "Attention" appears only as a mechanism word in the gap-fade nodes.
- The nearest result is the swing desk's gap-up fade in high-turnover names (an attention proxy,
  reversal side, approved to validation 2026-12-18). It is gap-conditioned and points the
  opposite way, so this is a new test, not a re-run.

## Data and timing (verified, tested)

- **Source.** Wikimedia REST pageviews API, per article, daily, `agent=user` (bots excluded),
  2023-01-01..2025-06-30, fetched 2026-12-22.
  - The API returns no row for a 0-view day; `as_series` fills those with 0.
  - Test: `test_a_day_the_api_omits_counts_as_zero_views_not_as_missing`.
- **Map.** `catalysts/wiki_map.csv`: the 491 tight-set names mapped to their English Wikipedia
  article.
  - 420 came from a Wikidata ticker match; 71 were resolved by hand (`method` column).
  - Coverage: 491 / 491 = 100%. A 25-row spot check was all correct.
  - Two rows are flagged: GE (General_Electric → GE_Aerospace in 2024) and EQR (Wikidata title
    Vivmark_Residential).
  - GOOG/GOOGL, FOX/FOXA and NWS/NWSA share one article each.
- **Timing.** A day's count is a UTC day, which ends at 19:00/20:00 ET on that date. Day D is usable
  only from the open of the first session after D.
  - Test: `test_day_d_is_usable_from_the_next_session_open_never_the_same_day`, which includes Good
    Friday.
  - Mutation check: red with same-day use.
- **Signal at decision session S.** abnormal = log(views over the 7 days S−7..S−1) − log(median of
  the 8 prior 7-day sums), as Da, Engelberg & Gao define it on weekly search volume.
  - Test: `test_abnormal_attention_uses_the_7_days_before_the_session_against_8_prior_weeks`.
  - Mutation check: red with day S included.
  - A (name, session) whose 9-week window holds a zero-view week is dropped. That is usually an
    article that did not exist yet, or a rename whose earlier views sit under the old title.
- **Decision sessions.** Every 10th discovery session from 2024-01-02. Each 10-session hold ends
  before the next decision, so the periods are independent cross-sections.
  - Test: `test_decision_sessions_are_10_apart_and_every_hold_ends_inside_the_window`.
  - Mutation check: red with the end bound off by one.

## Power (counts only)

Measured 2026-12-22 by `python -m research_desk.wiki_screen` on the full map (all 491 names have
pageviews; 437,115 article-days in `catalysts/wiki_pageviews.csv.gz`, fetched one request at a time,
honoring Wikimedia's 429 / Retry-After):

- 374 discovery sessions. **37 decision sessions** (2024-01-02 .. 2025-06-10), 19 in the first half
  and 18 in the second; 33 ex-crash.
- 458–485 tight names have a usable score per decision (median 476).
- Top decile: median 47 per period, **1,736 stock-periods**.
- Effective sample: 37 periods, which clears the head of desk's ≥ 30-period condition.
- EQR: the Wikidata title Vivmark_Residential 404s on the API; the map was corrected to
  Equity_Residential (full 2023–2025 history) before any return was read.

## Proposed pre-registration (for approval before any return is read)

**Return.**
- `xout_dopen_d10`: the decision session's open → 10 sessions later, SPY-adjusted.
- Cost: the desk's 10 bps.
- The period's portfolio is the equal-weight average over its decile.

| id | Claim | Side |
|---|---|---|
| **A1 (primary, as published)** | top-decile abnormal attention outperforms over 10 sessions | long |
| T1 (tweak, the published size split) | A1 within the bottom half of the tight set by `pre_mcap` that session | long |
| T2 (tweak, attention without a price move) | A1 with \|`pre_ret5`\| below that session's cross-sectional median | long |

**Control (desk standard).**
- The same names on random decision sessions at least 10 sessions from any of their top-decile
  sessions, with the same hold and cost, sampled 1:1.
- Also reported: the excess over the equal-weight tight universe for the same period.

**Bar (discovery).**
- n ≥ 80.
- Mean net > 0.
- t_day ≥ 2, clustered by decision session. It rests on about 37 points.
- Both halves > 0. Ex-crash > 0, with the 2025-03..04 periods dropped.
- Beats the matched control by Welch t ≥ 2.
- If A1 fails, a tweak needs t ≥ 3.

**Not tested.**
- The published reversal leg (weeks 3–52). The every table holds horizons up to 10 sessions
  only, and adding it would be a third tweak.

**Then.** Only a stock-level pass gets a vehicle: a call debit spread, priced on QC with
realistic fills. Validation is the head of desk's dispatch.

**Prior.**
- The published effect is in Russell 3000 names in 2004–2008, strongest in small caps.
- The tight set is liquid large caps, where retail attention moves prices least.
- Moat et al.'s result is on the Dow 30 index level, not on single-stock drift.
- So I expect t ≈ 1 for A1. T1 has the best chance.

## Results (discovery, run 2026-12-22, `python -m research_desk.wiki_screen`)

Net of 10 bps, `xout_dopen_d10`. t_wk is clustered by ISO week, which is one period each here. The
period t and hit rate are over the 37 period means. Control: the same names on their non-top decision
sessions, sampled 1:1 (seed 20261222).

| id | n | periods | mean | t_wk | period t | period hit | h1 / h2 | ex-crash | vs EW universe (t) | control mean | Welch t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A1 | 1,736 | 37 | −0.31% | −1.15 | −1.16 | 38% | −0.38 / −0.24 | −0.45% | −0.04% (−0.24) | −0.15% | −0.73 |
| T1 small | 811 | 37 | −0.22% | −0.61 | −0.63 | 43% | −0.33 / −0.14 | −0.40% | +0.03% (+0.11) | −0.22% | −0.01 |
| T2 quiet | 777 | 37 | −0.31% | −0.97 | −1.10 | 35% | −0.38 / −0.30 | −0.38% | −0.07% (−0.35) | −0.28% | −0.11 |

**Verdict: all fail.** A1's mean is negative and the excess over the universe is nil. T1 and T2 are far
from t ≥ 3. No vehicle. Line closed; the loader and the pageview table stay as reusable data.
