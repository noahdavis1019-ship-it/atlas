"""R-3: Test for 2-of-4 gap - record_candidates must write all candidates or fail loudly."""
from pathlib import Path
import pytest

from atlas.picker import candidates


def test_record_candidates_writes_all_or_fails_loudly(tmp_path):
    """If 4 candidates are provided, either 4 files are written or an exception is raised.

    This test guards against the 2-of-4 gap: `crossed=4` but only 2 files written.

    Single failure reason: record_candidates silently skipped or swallowed an exception
    for some candidates without raising or logging.
    """
    # Create 4 candidates
    # U-7: All scanner output includes signal_bar_date
    evaluated = [
        {"ticker": f"SYM{i}", "date": "2026-09-20", "strategy": "willr_oversold", "strategy_version": "willr_oversold@1",
         "rank": i+1, "score": -95.0-i, "entry_price_ref": 100.0+i,
         "signal_bar_date": "2026-09-18",  # U-7: Friday before Saturday scan
         "reason_not_taken": "market_closed"}
        for i in range(4)
    ]

    # Record them all
    count = candidates.record_candidates(
        evaluated,
        entered=set(),
        session="2026-09-20",
        base_dir=tmp_path / "candidates"
    )

    # Assert: count returned equals input count
    assert count == 4, \
        f"record_candidates returned {count} but was given {len(evaluated)} candidates"

    # Assert: actual files written equals count
    cand_dir = tmp_path / "candidates" / "2026-09-20"
    files = list(cand_dir.glob("*.md"))
    assert len(files) == 4, \
        f"Expected 4 files in {cand_dir}, found {len(files)}: {[f.name for f in files]}"

    # Assert: each ticker got exactly one file
    tickers_written = {f.stem.split("-")[0] for f in files}
    tickers_expected = {c["ticker"] for c in evaluated}
    assert tickers_written == tickers_expected, \
        f"Missing tickers: {tickers_expected - tickers_written}"


def test_record_candidates_with_invalid_reason_raises_immediately(tmp_path):
    """If a candidate has invalid reason_not_taken, raise immediately (don't skip it).

    Single failure reason: record_candidates caught and swallowed the ValueError
    from write_candidate instead of propagating it.
    """
    # U-7: All scanner output includes signal_bar_date
    evaluated = [
        {"ticker": "GOOD", "date": "2026-09-20", "strategy": "willr_oversold", "strategy_version": "willr_oversold@1",
         "rank": 1, "score": -99.0, "entry_price_ref": 100.0,
         "signal_bar_date": "2026-09-18",  # U-7: Friday before Saturday scan
         "reason_not_taken": "market_closed"},
        {"ticker": "BAD", "date": "2026-09-20", "strategy": "willr_oversold", "strategy_version": "willr_oversold@1",
         "rank": 2, "score": -98.0, "entry_price_ref": 101.0,
         "signal_bar_date": "2026-09-18",  # U-7: Friday before Saturday scan
         "reason_not_taken": "invalid_reason"},  # Not in VALID_REASONS
        {"ticker": "GOOD2", "date": "2026-09-20", "strategy": "willr_oversold", "strategy_version": "willr_oversold@1",
         "rank": 3, "score": -97.0, "entry_price_ref": 102.0,
         "signal_bar_date": "2026-09-18",  # U-7: Friday before Saturday scan
         "reason_not_taken": "market_closed"},
    ]

    # This should raise ValueError immediately when processing BAD
    with pytest.raises(ValueError, match="Invalid reason_not_taken"):
        candidates.record_candidates(
            evaluated,
            entered=set(),
            session="2026-09-20",
            base_dir=tmp_path / "candidates"
        )

    # Assert: only GOOD was written (BAD caused immediate failure)
    cand_dir = tmp_path / "candidates" / "2026-09-20"
    if cand_dir.exists():
        files = list(cand_dir.glob("*.md"))
        # Should have at most 1 file (GOOD), not 2 (which would mean BAD was skipped)
        assert len(files) <= 1, \
            f"Should have stopped at first invalid reason, but found {len(files)} files"
