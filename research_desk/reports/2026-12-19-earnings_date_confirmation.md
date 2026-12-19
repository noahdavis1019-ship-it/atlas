# Earnings-date confirmation spot-check for M2b (E-dclose-d5.PREK), 2026-12-19

**Question (head of desk).** M2b enters 6 sessions before the ACTUAL report (`pre_earn_conf_k == 6`,
which reads the future). Tradeable only if the date was public by then. Check 10 random name-quarters;
if more than 1 in 10 fail, the result is untradeable regardless of returns.

**Sample.** 10 report events from the every table, tight set, discovery window, drawn with
`rep.sample(10, random_state=20261219)` over `earn_8k == 1 & pre_tight == 1`. The entry is the close
6 sessions before the earn_8k date (the first session the results are public).

**Sources tried.** SEC full-text search (efts.sec.gov) for date announcements in the 60 days before
each report: 0 hits for all 10 (companies announce report dates by press release, rarely by 8-K).
Then web search (Business Wire / PR Newswire / company IR pages), 2 rounds, 14 searches.

| Name | Report (earn_8k date) | Entry close | Date announced | Source | Known at entry? |
|---|---|---|---|---|---|
| VRTX | 2024-08-01 after close (08-02) | 2024-07-25 | 2024-07-01 | Business Wire "Vertex to Announce Second Quarter 2024 Financial Results on August 1" | yes |
| ACGL | 2024-04-29 after close (04-30) | 2024-04-22 | 2024-03-26 | Business Wire "Arch Capital Group Ltd. to Report 2024 First Quarter Results on April 29" | yes |
| AXON | 2025-02-25 after close (02-26) | 2025-02-18 | 2025-02-13 | PR Newswire via Yahoo "Axon to Release Fourth Quarter 2024 Earnings on February 25, 2025" | yes (3 sessions before entry) |
| ABBV | 2024-07-25 before open | 2024-07-17 | 2024-07-02 | PR Newswire "AbbVie to Host Second-Quarter 2024 Earnings Conference Call" | yes |
| BXP | 2024-10-29 after close (10-30) | 2024-10-22 | 2024-10-02 | Business Wire "BXP to Release Third Quarter 2024 Financial Results on October 29, 2024" | yes |
| WDAY | 2024-11-26 after close (11-27) | 2024-11-19 | not found | (FY26 Q3 analogue was announced 2025-11-04 for 11-25, 3 weeks ahead) | unverified |
| TRGP | 2024-11-05 before open | 2024-10-28 | not found | (a "Timing of Third Quarter 2024 Earnings Webcast" release exists; its date was not shown) | unverified |
| FCX | 2024-04-23 before open | 2024-04-15 | not found | | unverified |
| IRM | 2025-05-01 before open | 2025-04-23 | not found | (Q1 2023 analogue "Schedules First Quarter 2023 Earnings Release" 2023-04-17 for 05-04, 13 days ahead) | unverified |
| BBY | 2024-11-26 before open | 2024-11-18 | not found | | unverified |

**Result.** 5 of 10 confirmed public before the entry close; 0 found to fail; 5 unverified (no
announcement located for that quarter; analogues for WDAY and IRM show 2-3 weeks of notice).

**Verdict on the assumption.** NOT established at the 9/10 standard: the check can certify only 5/10.
Nothing found contradicts it (no sampled date was announced inside the 6-session window). A full
answer needs a point-in-time earnings calendar with announcement timestamps (a paid data source);
the free sources above cannot close the 5 gaps.
