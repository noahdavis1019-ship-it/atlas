"""X-1: Test --as-of prevents future bar leakage by truncating to correct date.

Single failure reason: If this test fails, --as-of allowed the scanner to use bars
from after the as-of date, creating candidates with signal_bar_date > scan date.
"""
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd
import pytest

from atlas.execute.broker import FakeBroker
from atlas.execute.types import Clock
from atlas.picker import scan
from atlas.record.store import Store


def test_as_of_truncates_bars_to_prevent_future_leakage(tmp_path, monkeypatch):
    """--as-of Sunday with bars through Wednesday → signal uses Friday's bar.

    X-1: Bars fetched through Wednesday 2026-09-23, --as-of Sunday 2026-09-20.
    Scanner should truncate to Friday 2026-09-18 (last trading day before Sunday).
    signal_bar_date must be 2026-09-18, not 2026-09-23 or 2026-09-21.

    Single failure reason: scan.scan_and_rank() did not truncate bars when as_of was given,
    allowing signals to use future bars (bars after the as_of date).
    """
    broker = FakeBroker(cash=2000.0, prices={"TEST": 100.0})

    # Set broker clock to Wednesday 2026-09-23 (when we're running the scan)
    wednesday = datetime(2026, 9, 23, 14, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    broker._clock = Clock(
        timestamp=wednesday.astimezone(ZoneInfo("UTC")),
        is_open=True,
        next_open=datetime(2026, 9, 24, 9, 30, 0, tzinfo=ZoneInfo("America/New_York")),
        next_close=datetime(2026, 9, 23, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    )

    # Mock universe to return single test symbol
    def mock_get_universe(broker):
        return ["TEST"], {
            "panel": 1,
            "tradable_and_fractionable": 1,
            "snapshot_fetch_failed": 0,
            "below_floors": 0,
            "above_floors": 1
        }
    monkeypatch.setattr("atlas.picker.universe.get_universe", mock_get_universe)

    # Mock bars: Return data through Wednesday 2026-09-23
    # Need at least 19 bars for willr (14-period + 5 minimum)
    # Make Friday AND later bars oversold so signal fires
    # Without truncation: uses Wednesday bar (signal_bar_date = 2026-09-23)
    # With truncation: uses Friday bar (signal_bar_date = 2026-09-18)
    def mock_get_bars_batch(syms, lookback_days):
        # Start 30 business days before Wednesday to ensure enough bars after truncation
        dates = pd.date_range(start="2026-08-14", end="2026-09-23", freq="B")

        # Build data with normal bars, then set oversold based on DATE
        data = {
            "Open": [100.0] * len(dates),
            "High": [102.0] * len(dates),
            "Low": [99.0] * len(dates),
            "Close": [100.0] * len(dates),
            "Volume": [1_000_000] * len(dates)
        }
        df = pd.DataFrame(data, index=dates)

        # Make specific dates oversold: Friday 9/18, Monday 9/21, Tuesday 9/22, Wednesday 9/23
        # This ensures signal fires whether truncated or not, but DATE changes
        oversold_dates = ["2026-09-18", "2026-09-21", "2026-09-22", "2026-09-23"]
        for date_str in oversold_dates:
            if date_str in df.index.strftime("%Y-%m-%d").tolist():
                df.loc[date_str, "Low"] = 80.0
                df.loc[date_str, "Close"] = 80.5

        return {"TEST": df}

    monkeypatch.setattr("atlas.data.bars.get_daily_bars_batch", mock_get_bars_batch)

    # Run scan with --as-of Sunday 2026-09-20
    report, ranked = scan.scan_and_rank(broker, as_of="2026-09-20")

    # Should find at least one signal (Monday bar has willr < -95)
    assert report["crossed"] >= 1, f"Expected signal to cross threshold, got {report}"
    assert len(ranked) >= 1, f"Expected at least one ranked signal, got {len(ranked)}"

    # Check signal_bar_date - must be Friday 2026-09-18 (last trading day before Sunday)
    sig = ranked[0]
    assert sig["signal_bar_date"] == "2026-09-18", (
        f"signal_bar_date={sig['signal_bar_date']} should be 2026-09-18 (Friday before Sunday). "
        f"Got later date, indicating future bar leakage."
    )
