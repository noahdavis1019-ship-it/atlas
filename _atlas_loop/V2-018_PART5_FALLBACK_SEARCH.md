# V2-018 Part 5 — Fallback Universe Search Results

## Search Conducted

Searched for cached/fallback universe paths using multiple grep patterns:
1. `grep -r "cache\|fallback\|backup"` (no results related to universe)
2. `grep -r "PANEL_FREE\|S.*P.*500\|panel.*v1"` (found references)
3. `grep -r "\.json\|\.txt\|\.csv"` with file I/O patterns (no results)
4. `grep "return.*PANEL_FREE\|return.*panel"` (found fallback behavior)

## Fallback Behavior Found

### Location 1: Test Mode Fallback
**File:** `atlas/picker/universe.py`
**Line:** 87-93
**Code:**
```python
if broker is None:
    # No broker available - return full panel (e.g., for tests)
    counts["tradable_and_fractionable"] = counts["panel"]
    counts["snapshot_fetch_failed"] = 0
    counts["below_floors"] = 0
    counts["above_floors"] = counts["panel"]
    return PANEL_FREE_V1_TICKERS, counts
```

**Purpose:** When `broker=None` (test mode), bypass all API calls and return the full 501-symbol panel without filtering.

**Risk:** Low. Only used in tests with FakeBroker.

---

### Location 2: Asset Filter API Failure Fallback
**File:** `atlas/picker/universe.py`
**Line:** 147-150 (in `_filter_tradable_and_fractionable`)
**Code:**
```python
except Exception as e:
    # On API error, warn and return full panel (degraded mode)
    print(f"[universe] WARNING: asset filter failed ({e}), using full panel")
    return symbols
```

**Purpose:** If `/v2/assets?status=active` fails (network error, auth failure, etc.), return the full input list (PANEL_FREE_V1_TICKERS) without filtering for tradable/fractionable.

**Risk:** MEDIUM.
- If this fallback triggers on a live run, the universe would skip the tradable/fractionable filter
- Symbols like delisted tickers or non-fractionable stocks could enter the universe
- The warning would print but the run would continue
- No check in nightly.py to detect this degraded mode

**Observed:** Not triggered in 2026-09-14 to 2026-09-16 runs (501→498 shows filter worked)

---

### Location 3: Liquidity Filter API Failure Fallback
**File:** `atlas/picker/universe.py`
**Line:** 233-236 (in `_filter_liquidity`)
**Code:**
```python
except Exception as e:
    # Top-level failure - count all symbols as fetch_failed
    print(f"[universe] WARNING: liquidity filter failed ({e}), counting all as fetch_failed")
    return [], len(symbols), 0
```

**Purpose:** If the snapshot API fails at the top level (not batch-level), return empty filtered list and count all symbols as fetch_failed.

**Risk:** LOW (after V2-018 Parts 1-3).
- Returns empty list → triggers universe_empty hard failure (V2-018 Part 1)
- Correctly counts as fetch_failed, not below_floors (V2-018 Part 2)
- Should not trigger now that endpoint is fixed (V2-018 Part 3)

---

## No Cached File Fallback Found

**Searched for:**
- JSON/CSV/TXT file reads in picker module
- Hardcoded backup symbol lists outside PANEL_FREE_V1_TICKERS
- Cached universe loaded from disk

**Result:** None found.

The only symbol list is `PANEL_FREE_V1_TICKERS` defined inline at universe.py:31 (501 symbols).
No external file is read as a fallback.

---

## Conclusion

**Fallback behavior exists at 3 locations:**

1. **universe.py:87-93** — Test mode (broker=None) returns full panel
   Risk: LOW (test-only)

2. **universe.py:147-150** — Asset filter failure returns full panel
   Risk: MEDIUM (degraded mode silent except for WARNING print)

3. **universe.py:233-236** — Liquidity filter failure returns empty list + fetch_failed count
   Risk: LOW (triggers hard failure, correct attribution)

**No cached file fallback found.**

**Recommendation for future work:**
Consider failing hard (like universe_empty) when asset filter fallback triggers, rather than silently degrading to unfiltered universe.
