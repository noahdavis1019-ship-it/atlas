# Atlas v2 — Decisions

Engineering decisions made during development, with dates and reasoning.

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
