# Atlas v2 — Decisions

Engineering decisions made during development, with dates and reasoning.

## 2026-09-24 — M-1b: Three fixes to M-1

**F-1 — Seed reproducibility:** M-1 claimed reproducible seeding with `seed = hash(session_date)`, but Python's hash() is randomized per process by PYTHONHASHSEED. Every nightly run (new process) produced a different seed for the same date, breaking reproducibility. Fixed to `seed = int(hashlib.sha256(session_date.encode()).hexdigest()[:16], 16)` for process-stable derivation. Cross-process test added proving stability.

**F-2 — Refused counter:** `report["refused"] = refused_count` overwrote instead of incrementing, losing earlier refusals. Changed to `report["refused"] += refused_count`. Counter now aggregates: after-hours runs, late entries (lateness guard), sizing failures, session idempotency guard, and individual broker rejections.

**F-3 — Candidate files:** candidates/2026-09-24/ (105 files) were left untracked, incorrectly citing "rule 1". Rule 1's stated exception IS candidate files. Committed.

**F-4 — Synchronization consequence (unmeasured risk profile change):** Filling 5 positions in one session synchronizes the book: all 5 exit on the same session 5 days later. The previous 1-per-night rule staggered entries/exits across sessions. The Forge's all-signals baseline had continuously overlapping entries (multiple independent mean-reversion bets at different phases), not a synchronized block that exits together. This changes volatility and drawdown characteristics in unmeasured ways. The change stands because the deployed ranking rule was measured harmful, but forward evidence will reflect synchronized exits, not the staggered profile the Forge tested.

**Decision date:** 2026-09-24

## 2026-09-24 — M-1: Selection rule change — random selection replaces willr-depth ranking

**What:** Deployed willr-depth ranking (most-negative willr first, alphabetic tie-break) measured 2.11 standard deviations WORSE than random selection at equal concentration (1 position/day).

**Measured in Forge on panel_free_v1 (1962-2015, daily bars, same cost model):**
Excess Sharpe vs equal-weight drift benchmark:
- All signals equal weight: +0.7040
- 1/day least-negative willr: -0.1260
- 1/day uniform random (30 seeds): -0.0994 +/- 0.1081 (std dev)
- 1/day most-negative, random tie: -0.2641
- 1/day most-negative, alphabetic tie: -0.3272 (deployed rule)

**Z-score:** (deployed - random_mean) / random_std = (-0.3272 - (-0.0994)) / 0.1081 = -2.11

**Changes (M-1):**
1. Entry loop now fills up to MAX_POSITION_COUNT (5) positions per session, not exactly 1
2. Selection changed from willr-depth ranking to uniform random selection with seeding (seed derivation corrected in M-1b F-1)
3. Every signal gets a candidate file with taken: true/false and reason_not_taken set to "book_full" (portfolio full) or "not_selected" (random selection did not pick)
4. selection_seed written to every candidate file for reproducibility (corrected in M-1b F-1)

**Reasoning (Rule 5):**
- Admits: Within-design comparison justifies removing a harmful selection rule
- Rejects: Claim that random selection is validated (it is not; DSR haircut 1.3784 graduates ZERO specs)
- Distribution: This change is justified by deployed vs random at equal concentration, not by validation of the new rule
- Consequence: Forward trades now accumulate under random selection to measure whether concentration itself (vs equal-weight all signals) carries edge

**Decision date:** 2026-09-24

## 2026-09-22 — K-1: Snapshot timestamp bug — UTC storage and datetime comparison

**What:** Actions run 35796330928 reported $10 cash drift from a fill 12 minutes BEFORE the snapshot being counted as AFTER the snapshot due to timestamp handling bugs.

**Root cause:** Two bugs in reconcile.py:
1. Line 97: `broker.clock().timestamp.isoformat().replace("+00:00","Z")` only converted UTC offsets to Z, leaving ET offsets like `-04:00` intact, violating GLOSSARY rule "timestamps stored UTC, displayed ET"
2. Line 165: String comparison `fill_time > snapshot_time` sorted `"19:01:41Z" > "19:13:37-04:00"` lexically (Z > - in ASCII) rather than chronologically, incorrectly treating the 15:01 ET fill as AFTER the 15:13 ET snapshot

**Incident details:**
- Snapshot taken at 15:13:37 ET (stored as `2026-09-22T19:13:37.249242-04:00`)
- Fill at 15:01:41 ET (stored as `2026-09-22T19:01:41Z`)
- String comparison: `"19:01:41Z" > "19:13:37-04:00"` = true (WRONG)
- Datetime comparison: fill at 19:01:41 UTC < snapshot at 19:13:37 ET (15:13:37 ET = 19:13:37 UTC) = correct

**Fixes applied (K-1):**
1. reconcile.py:102: Added `.astimezone(ZoneInfo("UTC"))` before `.isoformat()` to force UTC conversion, ensuring snapshot timestamps always end with Z
2. reconcile.py:173: Changed from string comparison to `datetime.fromisoformat()` parsing both sides as timezone-aware datetimes, comparing chronologically
3. Added Rule-5 comments at both locations explaining what each admits/rejects and citing the Actions run 35796330928 incident
4. Added `from datetime import datetime` import

**Tests added:**
- `test_snapshot_stored_in_utc`: Verifies snapshot timestamp ends with Z (UTC), not -04:00 (ET offset)
- `test_fill_before_et_snapshot_not_counted_as_since`: Reproduces the Actions run 35796330928 scenario (fill 12 min before snapshot)
- `test_fill_after_snapshot_is_counted`: Verifies fill 1 second after snapshot is counted correctly

**Verification:** Fresh store resync + reconcile on 2026-09-22: drift=0, fills_since_snapshot=0.

## 2026-09-22 — G-5 workflow incident: dry-run mode executed smoke and placed real order

**What:** GitHub Actions workflow run 35771034014 (workflow_dispatch with mode=dry-run) executed `atlas smoke` instead of `atlas nightly --dry-run` and placed a real SPY order on the paper account at 2026-09-22T19:01:41Z (15:01:41 ET).

**Root cause:** Workflow file commit 097aaf8 mapped the dry-run input to the `smoke` command (line 74: `echo "mode=smoke" >> $GITHUB_OUTPUT`). The comment on line 73 incorrectly claimed smoke was "nightly with dry_run=True", but smoke is a manual Phase 0 test command that places real orders.

**Order details (from store):**
- Order ID: b29fcfff-6b67-4b81-b72f-6d275a9f2337
- Client Order ID: atlas-105cb9c8b3604d3a
- Symbol: SPY
- Side: buy
- Status: filled
- Submitted at: 2026-09-22T19:01:41.924142298Z (15:01:41 ET)
- Filled qty: 0.012910546 shares
- Filled avg price: $773.786
- Notional: $10.00

**Fixes applied:**
1. Commit b431c58 (2026-09-22 15:06:48 ET): Changed workflow to map dry-run to `nightly --dry-run` (cli.py:564 - evaluates universe, submits nothing)
2. This commit (J-1): Added `ATLAS_CI=1` environment variable to workflow and guard in `cmd_smoke` (cli.py:93) refusing execution when `ATLAS_CI=1` set
3. Test added: `test_smoke_refuses_when_atlas_ci_set` (test_cli_and_parsing.py:43) asserts exit code 3 and refusal message

**Position closed:** SPY position (0.012910546 shares) closed on 2026-09-22 after incident documentation.

## 2026-09-22 — J-2 unreproducible $9.99 drift on fresh store resync

**What:** On 2026-09-22, a fresh-store `atlas resync` in GitHub Actions reported a $9.99 cash drift with 1 fill since snapshot while the stray SPY position from the G-5 incident was open. After closing the SPY position, two fresh-store resyncs (separate temp directories) both reported drift=0.

**Evidence:** Fresh-store test results (J-2b):
```
ATLAS_HOME=$(mktemp -d) .venv/bin/atlas resync
drift: 0

ATLAS_HOME=$(mktemp -d) .venv/bin/atlas resync
drift: 0
```

**Mechanism:** Not identified. The snapshot boundary comparison (reconcile.py:161-173) uses strict `>` to filter fills after snapshot timestamp. The SPY position fills were the only fills present when the drift occurred.

**Status:** Not reproducible after SPY position closure. If drift recurs in CI, capture: fills from Alpaca via Broker class, snapshot row from store, comparison code output with fill timestamps before changing anything.

## 2026-09-21 — BB-1 pagination incident: partial universe evaluated (2026-09-14 to 2026-09-21)

**What:** From universe widening (V2-011a, 2026-09-14 10:24 ET) until BB-1 pagination fix (2026-09-21 21:52 ET), batch bar fetches read only the first page of paginated responses. Scans evaluated approximately 21 of 501 symbols while `evaluated` field reported 498.

**Impact on 2026-09-18 scan:** On the full universe list for 2026-09-18, 5 symbols tied at willr=-100.0: AEE, AVY, MKC, NSC, STZ.

- With pre-DD1 alphabetical tie-break, AEE would have ranked first (alphabetically earliest).
- With DD-1 tie-break by range20_atr, AEE ranks first (tightest base: range20_atr=4.63).
- Both rules pick the same symbol (AEE) for this date.

**Forward trades in affected window (2026-09-14 through 2026-09-21):** One entry (MKC), two fills. Query from Alpaca via Broker class:

```
2026-09-21T13:31:49.407129Z MKC   buy  qty=7 @ $49.12
2026-09-21T13:31:49.408688Z MKC   buy  qty=1.038680781 @ $49.12
```

The earlier SQLite store query returned 0 rows while Alpaca showed 2 fills; this is drift. Running `atlas reconcile` synced the fills (fills_new: 2, drift: 0 after sync).

**Position entered during incident:** MKC, 8.038680781 shares @ $49.12, 2026-09-21 09:31:49 ET (13:31:49 UTC). This entry was made by **PRE-fix code** (partial universe scan, ~21 symbols evaluated). The nightly ran at 09:25 ET on 2026-09-21, 12.5 hours **before** BB-1 fix was committed at 21:52 ET. On the full universe for signal bar 2026-09-18, **AEE would have been the pick** (rank 1, range20_atr=4.63), not MKC.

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
