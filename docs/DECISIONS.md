# Atlas v2 — Decisions

Engineering decisions made during development, with dates and reasoning.

## 2026-09-21 — BB-1 pagination incident: partial universe evaluated (2026-09-14 to 2026-09-21)

**What:** From universe widening (V2-011a, 2026-09-14 10:24 ET) until BB-1 pagination fix (2026-09-21 21:52 ET), batch bar fetches read only the first page of paginated responses. Scans evaluated approximately 21 of 501 symbols while `evaluated` field reported 498.

**Impact on 2026-09-18 scan:** On the full universe list for 2026-09-18, 5 symbols tied at willr=-100.0: AEE, AVY, MKC, NSC, STZ.

- With pre-DD1 alphabetical tie-break, AEE would have ranked first (alphabetically earliest).
- With DD-1 tie-break by range20_atr, AEE ranks first (tightest base: range20_atr=4.63).
- Both rules pick the same symbol (AEE) for this date.

**Forward trades in affected window (2026-09-14 through 2026-09-21):** None. Query from Alpaca fills via Store:

```sql
SELECT filled_at, symbol, side, qty, price FROM fills
WHERE filled_at >= '2026-09-14' AND filled_at < '2026-09-22'
```

Result: 0 rows. No positions were opened or closed during the pagination incident window.

**Positions not changed:** The partial-universe scans during this window did not result in any executions. Paper account positions remain consistent with pre-incident state.

**Resolution:** BB-1 commit (5ee8711) added pagination loop following `next_page_token` to exhaustion. Verified with three determinism runs on 2026-09-21: all evaluated 498 symbols and produced identical 88-candidate lists.

## 2026-09-10 — `rsi2_weekly` removed: invented, not ported

**What:** Removed `atlas/picker/rsi2_weekly.py` and its tests. Reverted nightly scanner to single-strategy (willr_oversold only).

**Why:** `rsi2_weekly` was invented during Phase 4, not ported from validated v1 strategy. Key differences from v1's `mean_reversion.py`:
- Different RSI estimator
- Different threshold (RSI(2) < 10 vs v1's threshold)
- No `weekly close > EMA(200-week)` trend filter (v1 had this)
- Emitted degenerate RSI=0.0 signals (HD, NKE) that represent "2 down weeks", not genuine extreme oversold

**Decision:** Weekly horizon returns in Phase 4 as a direct port of v1 `mean_reversion.py` with EMA(200-week) filter included, validated by entry-set agreement against v1 backtest results.

**Status:** Nightly job kept armed on `willr_oversold` alone.

**Decided by:** Noah (via PM)
