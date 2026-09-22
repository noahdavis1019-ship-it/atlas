"""Tests for atlas/picker/candidates.py — candidate recording.

Q-2 requirements:
- Unit test drives recorder with fixture report and asserts file count = evaluated - entered
- Test asserts recorder raises on reason_not_taken outside closed set
- Test exists that fails if recorder writes file for symbol that WAS entered
"""
from __future__ import annotations

import pytest
from pathlib import Path

from atlas.picker.candidates import (
    write_candidate,
    record_candidates,
    Candidate,
    VALID_REASONS,
    BANNED_FIELDS
)


def test_write_candidate_basic(tmp_path):
    """Write a candidate file with valid reason."""
    candidate: Candidate = {
        "ticker": "AAPL",
        "date": "2026-09-20",
        "signal_bar_date": "2026-09-18",  # T-2: Date of completed bar signal fired on (Friday before Saturday)
        "strategy": "willr_oversold",
        "strategy_version": "willr_oversold@1",
        "rank": 1,
        "score": -98.5,
        "entry_price_ref": 150.25,
        "taken": False,  # V-4: Not entered
        "sector": "Technology",
        "reason_not_taken": "ranked_below_cutoff"
    }

    filepath = write_candidate(candidate, tmp_path)

    # Assert file exists at correct path
    expected = tmp_path / "2026-09-20" / "AAPL-2026-09-20.md"
    assert filepath == expected
    assert filepath.exists()

    # Read content and verify frontmatter
    content = filepath.read_text()
    assert "---" in content
    assert "ticker: AAPL" in content
    assert "date: 2026-09-20" in content
    assert "strategy: willr_oversold" in content
    assert "rank: 1" in content
    assert "score: -98.5" in content
    assert "entry_price_ref: 150.25" in content
    assert "sector: Technology" in content
    assert "reason_not_taken: ranked_below_cutoff" in content

    # Assert no banned outcome fields
    for banned in BANNED_FIELDS:
        assert banned not in content, f"Banned field {banned} found in candidate file"


def test_write_candidate_invalid_reason_raises(tmp_path):
    """Recorder must raise ValueError on reason_not_taken outside closed set."""
    candidate: Candidate = {
        "ticker": "AAPL",
        "date": "2026-09-20",
        "signal_bar_date": "2026-09-18",  # T-2: Friday before Saturday
        "strategy": "willr_oversold",
        "strategy_version": "willr_oversold@1",
        "rank": 1,
        "score": -98.5,
        "entry_price_ref": 150.25,
        "taken": False,  # V-4: Not entered
        "sector": "Technology",
        "reason_not_taken": "invalid_reason"  # NOT in closed set
    }

    with pytest.raises(ValueError, match="Invalid reason_not_taken"):
        write_candidate(candidate, tmp_path)


def test_record_candidates_count_equals_evaluated_minus_entered(tmp_path):
    """V-4: Written file count must equal len(evaluated) (ALL crossings).

    This test drives the recorder with a fixture report and asserts the written
    file count equals total evaluated (both entered and not-entered).
    """
    # Fixture: 5 symbols evaluated, 2 entered
    evaluated = [
        {
            "ticker": "AAPL",
            "strategy": "willr_oversold",
        "strategy_version": "willr_oversold@1",
            "rank": 1,
            "score": -98.5,
            "entry_price_ref": 150.25,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",  # U-7: Friday before Saturday scan
        },
        {
            "ticker": "MSFT",
            "strategy": "willr_oversold",
        "strategy_version": "willr_oversold@1",
            "rank": 2,
            "score": -97.0,
            "entry_price_ref": 320.50,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",  # U-7: Friday before Saturday scan
        },
        {
            "ticker": "GOOGL",
            "strategy": "willr_oversold",
        "strategy_version": "willr_oversold@1",
            "rank": 3,
            "score": -96.0,
            "entry_price_ref": 140.75,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",  # U-7: Friday before Saturday scan
            "reason_not_taken": "ranked_below_cutoff"
        },
        {
            "ticker": "AMZN",
            "strategy": "willr_oversold",
        "strategy_version": "willr_oversold@1",
            "rank": 4,
            "score": -95.5,
            "entry_price_ref": 180.00,
            "sector": "Consumer",
            "signal_bar_date": "2026-09-18",  # U-7: Friday before Saturday scan
            "reason_not_taken": "order_refused"  # Broker refused
        },
        {
            "ticker": "NVDA",
            "strategy": "willr_oversold",
        "strategy_version": "willr_oversold@1",
            "rank": 5,
            "score": -94.0,
            "entry_price_ref": 450.25,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",  # U-7: Friday before Saturday scan
            "reason_not_taken": "ranked_below_cutoff"
        }
    ]

    # AAPL and MSFT were entered
    entered = {"AAPL", "MSFT"}
    session = "2026-09-20"

    count = record_candidates(evaluated, entered, session, tmp_path)

    # V-4: Assert count = len(evaluated) = 5 (ALL crossings get files)
    assert count == 5, f"Expected 5 candidate files (all crossings), got {count}"

    # Verify ALL files exist (entered and not-entered)
    assert (tmp_path / "2026-09-20" / "AAPL-2026-09-20.md").exists()
    assert (tmp_path / "2026-09-20" / "MSFT-2026-09-20.md").exists()
    assert (tmp_path / "2026-09-20" / "GOOGL-2026-09-20.md").exists()
    assert (tmp_path / "2026-09-20" / "AMZN-2026-09-20.md").exists()
    assert (tmp_path / "2026-09-20" / "NVDA-2026-09-20.md").exists()

    # Verify entered symbols have taken: true
    aapl_content = (tmp_path / "2026-09-20" / "AAPL-2026-09-20.md").read_text()
    msft_content = (tmp_path / "2026-09-20" / "MSFT-2026-09-20.md").read_text()
    assert "taken: true" in aapl_content
    assert "taken: true" in msft_content

    # Verify not-entered symbols have taken: false
    googl_content = (tmp_path / "2026-09-20" / "GOOGL-2026-09-20.md").read_text()
    assert "taken: false" in googl_content


# DELETED: test_no_candidate_file_for_entered_symbol - Q-2 test that asserted entered symbols
# get NO file. V-4 REVERSES this - entered symbols now GET files with taken: true.
# Replaced by test_v4_entered_symbol_gets_file_with_taken_true which asserts the OPPOSITE.


def test_all_valid_reasons_accepted(tmp_path):
    """All reasons in the closed set should be accepted."""
    for reason in VALID_REASONS:
        candidate: Candidate = {
            "ticker": "TEST",
            "date": "2026-09-20",
            "signal_bar_date": "2026-09-18",  # T-2: Friday before Saturday
            "strategy": "willr_oversold",
        "strategy_version": "willr_oversold@1",
            "rank": 1,
            "score": -98.0,
            "entry_price_ref": 100.00,
            "taken": False,  # V-4: Not entered
            "sector": "Test",
            "reason_not_taken": reason
        }

        # Should not raise
        filepath = write_candidate(candidate, tmp_path / reason)
        assert filepath.exists()


def test_no_banned_outcome_fields_in_written_files(tmp_path):
    """Verify no banned outcome fields appear in written files.

    This verifies the equivalent of:
    grep -rl "pnl_pct\|r_multiple\|outcome:\|win:" candidates/ | wc -l returns 0
    """
    # U-7: All scanner output includes signal_bar_date
    candidates = [
        {
            "ticker": "AAPL",
            "strategy": "willr_oversold",
        "strategy_version": "willr_oversold@1",
            "rank": 1,
            "score": -98.5,
            "entry_price_ref": 150.25,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",  # U-7: Friday before Saturday scan
            "reason_not_taken": "ranked_below_cutoff"
        },
        {
            "ticker": "MSFT",
            "strategy": "willr_oversold",
        "strategy_version": "willr_oversold@1",
            "rank": 2,
            "score": -97.0,
            "entry_price_ref": 320.50,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",  # U-7: Friday before Saturday scan
            "reason_not_taken": "already_held"
        }
    ]

    entered = set()
    session = "2026-09-20"

    record_candidates(candidates, entered, session, tmp_path)

    # Read all written files and check for banned fields
    day_dir = tmp_path / "2026-09-20"

    for md_file in day_dir.glob("*.md"):
        content = md_file.read_text()

        for banned in BANNED_FIELDS:
            # Check for "field:" pattern in frontmatter
            assert f"{banned}:" not in content, \
                f"Banned field {banned} found in {md_file.name}"


def test_features_mapping_roundtrips_through_yaml(tmp_path):
    """Y-4.4: Features mapping must round-trip through yaml.safe_load unchanged.

    Single failure reason: Features mapping does not survive YAML round-trip,
    causing data type changes (bool→str, float→int, etc.) or key/value loss.
    """
    import yaml

    # Create candidate with features containing various data types
    features_in = {
        "atr20_pct": 0.0267,  # float
        "atr20_pctile_252": 45.2,  # float
        "bb_width_pctile_126": 12.5,  # float
        "range20_atr": 1.23,  # float
        "bars_since_52w_high": 15,  # int
        "dist_52w_high_pct": -5.5,  # float (negative)
        "above_ema200": True,  # bool
        "vol_ratio_20": 1.8,  # float
        "dollar_vol_20": 100000000.0  # float (large)
    }

    candidate: Candidate = {
        "ticker": "TEST",
        "date": "2026-09-20",
        "signal_bar_date": "2026-09-18",
        "strategy": "willr_oversold",
        "strategy_version": "willr_oversold@1",
        "rank": 1,
        "score": -98.5,
        "entry_price_ref": 150.25,
        "taken": False,  # V-4: Not entered
        "sector": "Technology",
        "features": features_in,
        "reason_not_taken": "ranked_below_cutoff"
    }

    filepath = write_candidate(candidate, tmp_path)

    # Read back and parse YAML frontmatter
    content = filepath.read_text()

    # Extract frontmatter between --- markers
    parts = content.split("---")
    assert len(parts) >= 3, "Expected frontmatter between --- markers"
    frontmatter_text = parts[1]

    # Parse with yaml.safe_load
    parsed = yaml.safe_load(frontmatter_text)

    # Assert features mapping exists
    assert "features" in parsed, "features key missing from parsed YAML"
    features_out = parsed["features"]

    # Assert round-trip is exact (keys, values, types)
    assert features_out == features_in, \
        f"Features did not round-trip unchanged.\nIn:  {features_in}\nOut: {features_out}"

    # Verify specific data types preserved
    assert isinstance(features_out["atr20_pct"], float), "atr20_pct should be float"
    assert isinstance(features_out["bars_since_52w_high"], int), "bars_since_52w_high should be int"
    assert isinstance(features_out["above_ema200"], bool), "above_ema200 should be bool"


def test_candidate_with_banned_key_in_features_is_rejected(tmp_path):
    """CC-4: Candidate with banned key in features mapping is rejected.

    Single failure reason: write_candidate does not validate features keys,
    allowing metric/outcome fields to leak into candidate records.
    """
    # Candidate with pnl_pct (a banned metric field) in features
    candidate: Candidate = {
        "ticker": "TEST",
        "date": "2026-09-20",
        "signal_bar_date": "2026-09-18",
        "strategy": "willr_oversold",
        "strategy_version": "willr_oversold@1",
        "rank": 1,
        "score": -98.5,
        "entry_price_ref": 150.25,
        "taken": False,  # V-4: Not entered
        "sector": "Technology",
        "features": {
            "atr20_pct": 0.0267,
            "pnl_pct": 12.5,  # BANNED: outcome metric, not a characteristic
        },
        "reason_not_taken": "ranked_below_cutoff"
    }

    # Should raise ValueError on banned key in features
    with pytest.raises(ValueError, match="Banned field.*pnl_pct.*features"):
        write_candidate(candidate, tmp_path)


# V-4 Tests: Candidate files for ALL crossings (entered + not entered)

def test_v4_three_crossings_one_slot_three_files_written(tmp_path):
    """V-4: 3 crossings, 1 slot → 3 files written, one has taken: true.

    Single failure reason: record_candidates does not write files for entered symbols.
    """
    evaluated = [
        {
            "ticker": "AAPL",
            "strategy": "willr_oversold",
            "strategy_version": "willr_oversold@1",
            "rank": 1,
            "score": -98.5,
            "entry_price_ref": 150.25,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",
        },
        {
            "ticker": "MSFT",
            "strategy": "willr_oversold",
            "strategy_version": "willr_oversold@1",
            "rank": 2,
            "score": -97.0,
            "entry_price_ref": 320.50,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",
            "reason_not_taken": "ranked_below_cutoff"
        },
        {
            "ticker": "GOOGL",
            "strategy": "willr_oversold",
            "strategy_version": "willr_oversold@1",
            "rank": 3,
            "score": -96.0,
            "entry_price_ref": 140.75,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",
            "reason_not_taken": "ranked_below_cutoff"
        }
    ]

    entered = {"AAPL"}  # Only AAPL was entered (top ranked)
    session = "2026-09-20"

    count = record_candidates(evaluated, entered, session, tmp_path)

    # Assert 3 files written (all crossings)
    assert count == 3, f"Expected 3 candidate files, got {count}"

    # Verify all files exist
    aapl_file = tmp_path / "2026-09-20" / "AAPL-2026-09-20.md"
    msft_file = tmp_path / "2026-09-20" / "MSFT-2026-09-20.md"
    googl_file = tmp_path / "2026-09-20" / "GOOGL-2026-09-20.md"

    assert aapl_file.exists(), "AAPL file must exist (entered)"
    assert msft_file.exists(), "MSFT file must exist (not entered)"
    assert googl_file.exists(), "GOOGL file must exist (not entered)"

    # Check AAPL file has taken: true, no reason_not_taken
    aapl_content = aapl_file.read_text()
    assert "taken: true" in aapl_content, "Entered symbol must have taken: true"
    assert "reason_not_taken:" not in aapl_content, "Entered symbol must not have reason_not_taken"

    # Check MSFT and GOOGL have taken: false, reason_not_taken present
    msft_content = msft_file.read_text()
    assert "taken: false" in msft_content, "Non-entered symbol must have taken: false"
    assert "reason_not_taken: ranked_below_cutoff" in msft_content

    googl_content = googl_file.read_text()
    assert "taken: false" in googl_content
    assert "reason_not_taken: ranked_below_cutoff" in googl_content


def test_v4_already_held_symbol_gets_file(tmp_path):
    """V-4: Already-held symbol → file with taken: false, reason: already_held.

    Single failure reason: already_held symbols are skipped instead of recorded.
    """
    evaluated = [
        {
            "ticker": "AAPL",
            "strategy": "willr_oversold",
            "strategy_version": "willr_oversold@1",
            "rank": 1,
            "score": -98.5,
            "entry_price_ref": 150.25,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",
            "reason_not_taken": "already_held"
        }
    ]

    entered = set()  # Not entered (already held)
    session = "2026-09-20"

    count = record_candidates(evaluated, entered, session, tmp_path)

    assert count == 1, f"Expected 1 candidate file, got {count}"

    filepath = tmp_path / "2026-09-20" / "AAPL-2026-09-20.md"
    assert filepath.exists()

    content = filepath.read_text()
    assert "taken: false" in content
    assert "reason_not_taken: already_held" in content


def test_v4_broker_refusal_gets_file_and_continues(tmp_path):
    """V-4: Broker refusal → file with taken: false, reason: order_refused AND loop continues.

    Single failure reason: order_refused symbols either skip file write or halt the loop.
    Rule 7: one failure doesn't stop others.
    """
    evaluated = [
        {
            "ticker": "AAPL",
            "strategy": "willr_oversold",
            "strategy_version": "willr_oversold@1",
            "rank": 1,
            "score": -98.5,
            "entry_price_ref": 150.25,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",
            "reason_not_taken": "order_refused"
        },
        {
            "ticker": "MSFT",
            "strategy": "willr_oversold",
            "strategy_version": "willr_oversold@1",
            "rank": 2,
            "score": -97.0,
            "entry_price_ref": 320.50,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",
            "reason_not_taken": "ranked_below_cutoff"
        }
    ]

    entered = set()
    session = "2026-09-20"

    count = record_candidates(evaluated, entered, session, tmp_path)

    # Both files written (failure didn't stop loop)
    assert count == 2, f"Expected 2 candidate files, got {count}"

    aapl_file = tmp_path / "2026-09-20" / "AAPL-2026-09-20.md"
    msft_file = tmp_path / "2026-09-20" / "MSFT-2026-09-20.md"

    assert aapl_file.exists()
    assert msft_file.exists()

    aapl_content = aapl_file.read_text()
    assert "taken: false" in aapl_content
    assert "reason_not_taken: order_refused" in aapl_content


def test_v4_trading_day_never_writes_market_closed(tmp_path):
    """V-4: Trading-day run NEVER writes market_closed as reason.

    Single failure reason: market_closed reason appears in candidate files from trading-day runs.
    """
    # This is a constraint test - market_closed should only appear in Q-3 seven-day scanning
    # On a trading day, symbols should have other reasons (ranked_below_cutoff, etc.)

    evaluated = [
        {
            "ticker": "AAPL",
            "strategy": "willr_oversold",
            "strategy_version": "willr_oversold@1",
            "rank": 1,
            "score": -98.5,
            "entry_price_ref": 150.25,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",
            "reason_not_taken": "ranked_below_cutoff"  # Valid trading-day reason
        }
    ]

    entered = set()
    session = "2026-09-20"  # Friday (trading day)

    count = record_candidates(evaluated, entered, session, tmp_path)
    assert count == 1

    filepath = tmp_path / "2026-09-20" / "AAPL-2026-09-20.md"
    content = filepath.read_text()

    # market_closed should NOT appear
    assert "market_closed" not in content, "Trading-day run must not write market_closed reason"


def test_v4_entered_symbol_gets_file_with_taken_true(tmp_path):
    """V-4: REVERSES Q-2. Entered symbols GET candidate files with taken: true.

    Single failure reason: Entered symbols are skipped instead of recorded with taken: true.

    This is the OPPOSITE of test_no_candidate_file_for_entered_symbol (Q-2).
    Q-2 said: entered symbols get NO file.
    V-4 says: entered symbols GET a file with taken: true.
    """
    evaluated = [
        {
            "ticker": "AAPL",
            "strategy": "willr_oversold",
            "strategy_version": "willr_oversold@1",
            "rank": 1,
            "score": -98.5,
            "entry_price_ref": 150.25,
            "sector": "Technology",
            "signal_bar_date": "2026-09-18",
        }
    ]

    entered = {"AAPL"}  # AAPL WAS entered
    session = "2026-09-20"

    count = record_candidates(evaluated, entered, session, tmp_path)

    # Assert 1 file written (for entered symbol)
    assert count == 1, f"Expected 1 file for entered symbol, got {count}"

    # Assert file exists
    filepath = tmp_path / "2026-09-20" / "AAPL-2026-09-20.md"
    assert filepath.exists(), "Entered symbol MUST have a candidate file"

    # Assert file has taken: true
    content = filepath.read_text()
    assert "taken: true" in content, "Entered symbol must have taken: true"

    # Assert file does NOT have reason_not_taken
    assert "reason_not_taken:" not in content, "Entered symbol must not have reason_not_taken field"
