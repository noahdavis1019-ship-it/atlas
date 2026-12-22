# Event desk: Treasury auction RESULTS. Overlap check, lag, power, pre-registration (2026-12-22). DRAFT, no returns.

## What is already measured: intraday desk, 2026-12-19

Code `qc/fut_treasury.py`, run 50544666102, `reports/futures_events_results_2026-12-19.md`, Lou, Yan & Zhang supply idea:

| Rule | What it measured | Clusters | Result |
|---|---|---|---|
| T1 | short ZN from the close before a coupon-auction cluster's first day to the close of its last day | 54 | +3.3 bps net, t 0.45: fail. 10y/30y clusters: +18.7, t 1.18, n=18 |
| T2 | long ZN from the cluster's last-day close to the next close | 54 | −5.5, t −1.17: fail |

- Note (2026-12-20): QC labels ZN bars an hour early, so the "15:00" close was 16:00 ET. The verdict stands.
- Only the calendar (`catalysts/treasury_auctions.csv`, dates and close times) was used. **No auction
  results** (bid-to-cover, bidder shares, yields) have been used anywhere.

**The published drift** (Lou, Yan & Zhang 2013, RFS; working paper FMG DP684):
- Window: [−10, +10] trading days around 2-year note auctions, 1980–2008.
- Yields rise into the auction, significantly in the 4 days before. They fall after, significantly
  for 6 days.
- That is materially longer than T1/T2's windows. But coupon auctions now come almost every week
  (54 clusters in discovery). Five-day pre/post windows overlap, leaving about one independent
  window a month (~18).
- **Underpowered under the desk's n ≥ 80 rule. Not run.**

## New: auction results as next-session direction

**Data.** TreasuryDirect TA_WS (free), `research_desk/treasury_results.py` → `catalysts/treasury_results.csv`.
- Nominal coupons, 2023-01..2025-06: 214 auctions.
- Discovery: **126 auctions**, all with a 13:00 ET close, in 54 auction weeks: 2y 18, 3y 18, 5y 17,
  7y 19, 10y 18, 20y 18, 30y 18.
- They match the desk's calendar 126/126.

**Measures,** against the previous 6 auctions of the same original term. Only earlier auctions count:
- `btc_rel`: bid-to-cover / trailing mean − 1.
- `dealer_rel`: primary dealers' share of competitive par awarded − trailing mean. High = weak.
- `indirect_rel`: the same for indirect bidders. High = strong.

**Lag.**
- Results post within minutes of the 13:00 ET close; TreasuryDirect gives no timestamp.
- Entry is the ZN 15:00 ET settlement that day, at least 2 h later. That is QC label 14:00, since QC
  labels ZN bars one hour early.
- Exit: the next session's 15:00 ET settlement.
- Tests (`tests/test_treasury_results.py`) pin three things:
  - only earlier, same-tenor auctions enter the trailing mean (red if the shift is removed or the
    tenors are pooled);
  - entry at 15:00 ET;
  - the 14:00 QC label (red without the offset).

**Not proposed: "high yield vs the trailing average of the same tenor".** It tracks the rate trend,
not auction strength. The usual strength read is the tail (high yield vs the when-issued yield at
13:00), and when-issued quotes are not free.

## Proposed rules (approval before any return)

**Vehicle:** ZN front contract, back-adjusted, open-interest mapped, as in `fut_treasury`. Cost is
`FUTURES_EVENT_COST_BPS["ZN"]` = 1.7 bps.

| id | Signal | Trade (15:00 → next 15:00) |
|---|---|---|
| R1 (primary) | `btc_rel` | > 0 (strong): long ZN; < 0 (weak): short ZN |
| R2 (tweak) | `dealer_rel` | > 0 (weak): short; < 0: long |
| R3 (tweak) | `indirect_rel` | > 0 (strong): long; < 0: short |

**Bar (discovery):**
- n ≥ 80 (126);
- mean net > 0;
- t clustered by auction week (54 weeks) ≥ 2 for R1;
- both halves > 0;
- ex-crash > 0;
- beats the unconditional "long ZN from every auction-day 15:00 to the next" baseline on the same
  days, Welch t ≥ 1.5. The post-auction recovery alone is not the signal.

If R1 fails, R2 / R3 need t ≥ 3.

**Reported only, not a test:** TLT on the same signals, from the auction-day close to the next
close.

**Prior.** A strong or weak auction is mostly priced within minutes of 13:00, so I expect t < 1 at
the next session.
