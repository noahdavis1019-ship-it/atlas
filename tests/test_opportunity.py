"""Tests for Q-4: atlas opportunity command.

Learning loop's read side. Computed, never stored (rule 2).
Joins candidate files against filled orders and bar data to measure:
- taken vs not-taken forward return
- Spearman rank correlation between rank and forward return
- count of missing forward bars (missing ≠ zero)
"""
from __future__ import annotations

import pytest
from pathlib import Path
from datetime import datetime, timedelta

from atlas.picker import opportunity
from atlas.record.store import Store


def test_opportunity_no_insert_or_update():
    """opportunity.py must have NO INSERT or UPDATE statements (rule 2: compute, never store)."""
    from atlas.picker import opportunity
    from pathlib import Path

    opp_path = Path(opportunity.__file__)
    source = opp_path.read_text()

    # Check for SQL INSERT/UPDATE (case insensitive)
    source_upper = source.upper()
    assert "INSERT" not in source_upper, "opportunity.py must not contain INSERT"
    assert "UPDATE" not in source_upper, "opportunity.py must not contain UPDATE"


def test_opportunity_with_missing_bars_excludes_from_correlation(tmp_path):
    """Correlation computed over candidates with bars, missing count reported separately.

    Hand-built fixture: 10 candidates, 3 missing bars.
    Assert: correlation computed over 7, missing_bars_count=3.

    This test can fail for exactly one reason: correlation was computed over all 10
    instead of excluding the 3 with missing bars.
    """
    from unittest.mock import patch

    # Create candidate files: 10 candidates
    candidates_dir = tmp_path / "candidates"
    day_dir = candidates_dir / "2026-09-01"
    day_dir.mkdir(parents=True)

    # Write 10 candidate files
    for i in range(10):
        ticker = f"SYM{i:02d}"
        cand_file = day_dir / f"{ticker}-2026-09-01.md"
        cand_file.write_text(f"""---
ticker: {ticker}
date: 2026-09-01
strategy: willr_oversold
rank: {i + 1}
score: -{100 - i}
entry_price_ref: 100.0
sector: Test
reason_not_taken: ranked_below_cutoff
---

# {ticker} — 2026-09-01
""")

    # Mock bars: 7 symbols have bars, 3 are missing (SYM07, SYM08, SYM09)
    # bars.get_daily_bars returns pandas DataFrame with DatetimeIndex and OHLCV columns
    def mock_get_daily_bars(ticker, lookback_days):
        import pandas as pd

        if ticker in ["SYM07", "SYM08", "SYM09"]:
            # Missing bars - return None (as bars.get_daily_bars does)
            return None

        # Return DataFrame with entry at 2026-09-01 and 5 sessions forward
        # DataFrame structure: DatetimeIndex, columns: Open, High, Low, Close, Volume
        dates = []
        closes = []
        base_date = datetime(2026, 9, 1)
        for day_offset in range(10):
            bar_date = base_date + timedelta(days=day_offset)
            dates.append(bar_date)
            closes.append(100.0 + day_offset * 2.0)  # Rising prices

        df = pd.DataFrame({
            "Close": closes,
            "Open": closes,  # Not used by opportunity.py, but expected by bars schema
            "High": closes,
            "Low": closes,
            "Volume": [1000] * len(dates)
        }, index=pd.DatetimeIndex(dates))

        return df

    with patch("atlas.picker.opportunity.bars.get_daily_bars", side_effect=mock_get_daily_bars):
        store = Store(tmp_path / "test.sqlite")

        result = opportunity.compute_opportunity(
            store,
            since="2026-09-01",
            candidates_dir=candidates_dir
        )

    # Assert: correlation computed over 7 (10 - 3 missing)
    assert result["correlation_n"] == 7, \
        f"Correlation should be computed over 7 candidates (10 - 3 missing), got {result['correlation_n']}"

    # Assert: missing_bars_count = 3
    assert result["missing_bars_count"] == 3, \
        f"Expected 3 missing bars, got {result['missing_bars_count']}"

    # Assert: total = 10
    assert result["total_candidates"] == 10, \
        f"Expected 10 total candidates, got {result['total_candidates']}"


def test_opportunity_print_shows_denominators(tmp_path, capsys):
    """atlas opportunity --since prints all three metrics with denominators."""
    from unittest.mock import patch

    # Create minimal candidate setup
    candidates_dir = tmp_path / "candidates"
    day_dir = candidates_dir / "2026-09-01"
    day_dir.mkdir(parents=True)

    # One candidate
    cand_file = day_dir / "AAPL-2026-09-01.md"
    cand_file.write_text("""---
ticker: AAPL
date: 2026-09-01
strategy: willr_oversold
rank: 1
score: -99.0
entry_price_ref: 100.0
sector: Technology
reason_not_taken: ranked_below_cutoff
---

# AAPL — 2026-09-01
""")

    # Mock bars
    def mock_get_daily_bars(ticker, lookback_days):
        bars = []
        base_date = datetime(2026, 9, 1)
        for day_offset in range(10):
            bar_date = base_date + timedelta(days=day_offset)
            bars.append({
                "timestamp": bar_date.strftime("%Y-%m-%d"),
                "close": 100.0 + day_offset * 1.0
            })
        return bars

    with patch("atlas.picker.opportunity.bars.get_daily_bars", side_effect=mock_get_daily_bars):
        store = Store(tmp_path / "test.sqlite")

        result = opportunity.compute_opportunity(
            store,
            since="2026-09-01",
            candidates_dir=candidates_dir
        )

        # Print the report
        capsys.readouterr()  # Clear buffer
        opportunity.print_opportunity_report(result)
        output = capsys.readouterr().out

    # Assert: output contains all three metrics with denominators
    assert "Total candidates:" in output, "Report must show total candidates"
    assert "mean forward return:" in output or "denominator:" in output, \
        "Report must show taken/not-taken returns with denominators"
    assert "Rank correlation:" in output and "n=" in output, \
        "Report must show rank correlation with n (denominator)"
    assert "Missing forward bars:" in output and "denominator:" in output, \
        "Report must show missing bars with denominator"


def test_opportunity_taken_vs_not_taken_classification(tmp_path):
    """Candidates are correctly classified as taken vs not-taken based on fills."""
    from unittest.mock import patch

    # Create 3 candidates
    candidates_dir = tmp_path / "candidates"
    day_dir = candidates_dir / "2026-09-01"
    day_dir.mkdir(parents=True)

    for ticker in ["AAPL", "MSFT", "GOOGL"]:
        cand_file = day_dir / f"{ticker}-2026-09-01.md"
        cand_file.write_text(f"""---
ticker: {ticker}
date: 2026-09-01
strategy: willr_oversold
rank: 1
score: -99.0
entry_price_ref: 100.0
sector: Technology
reason_not_taken: ranked_below_cutoff
---

# {ticker} — 2026-09-01
""")

    # Mock bars for all symbols
    # bars.get_daily_bars returns pandas DataFrame with DatetimeIndex and OHLCV columns
    def mock_get_daily_bars(ticker, lookback_days):
        import pandas as pd

        dates = []
        closes = []
        base_date = datetime(2026, 9, 1)
        for day_offset in range(10):
            bar_date = base_date + timedelta(days=day_offset)
            dates.append(bar_date)
            closes.append(100.0 + day_offset * 1.0)

        df = pd.DataFrame({
            "Close": closes,
            "Open": closes,
            "High": closes,
            "Low": closes,
            "Volume": [1000] * len(dates)
        }, index=pd.DatetimeIndex(dates))

        return df

    with patch("atlas.picker.opportunity.bars.get_daily_bars", side_effect=mock_get_daily_bars):
        store = Store(tmp_path / "test.sqlite")

        # Add a fill for AAPL only (buy side = entry)
        # Note: We need to add orders and fills via the store's methods
        # For this test, we'll directly insert into the store (test setup only)
        import json
        now = datetime.now().isoformat()

        # Insert a fill for AAPL on 2026-09-01
        store._conn.execute(
            """INSERT INTO fills (activity_id, order_id, symbol, side, qty, price,
               filled_at, raw, seen_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            ("fill-1", "order-1", "AAPL", "buy", 10, 100.0,
             "2026-09-01T09:30:00Z", json.dumps({}), now)
        )
        store._conn.commit()

        result = opportunity.compute_opportunity(
            store,
            since="2026-09-01",
            candidates_dir=candidates_dir
        )

    # Assert: AAPL is taken, MSFT and GOOGL are not-taken
    assert len(result["taken_returns"]) == 1, "AAPL should be classified as taken"
    assert len(result["not_taken_returns"]) == 2, "MSFT and GOOGL should be not-taken"
