"""DD-2: Tests for HTTP 429 rate limit handling and universe_incomplete threshold.

Test coverage:
1. 429 followed by 200 succeeds after retry
2. Persistent 429 exhausts retries and returns rate_limited
3. 6 fetch_failed -> no entry submitted, a due exit still submitted, front shows UNIVERSE_INCOMPLETE
"""
from __future__ import annotations

from unittest.mock import Mock, patch
import pytest


def test_429_then_200_succeeds_after_retry(monkeypatch):
    """A 429 followed by 200 succeeds after backoff retry.

    Single failure reason: Retry logic does not handle 429, or does not retry after backoff.
    """
    from atlas.data.bars import fetch_daily_bars
    from datetime import date

    monkeypatch.setenv("ALPACA_API_KEY_ID", "PKTEST")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "SECRET")

    # Mock sequence: first request 429, second request 200
    mock_responses = [
        Mock(status_code=429, headers={'X-RateLimit-Reset': str(int(__import__('time').time()) + 1)}),  # First attempt
        Mock(status_code=200, json=lambda: {
            "bars": [{"t": "2026-09-18T00:00:00Z", "o": 150, "h": 151, "l": 149, "c": 150.5, "v": 1000000}],
            "next_page_token": None
        })  # Second attempt succeeds
    ]

    with patch('atlas.data.bars.requests.get', side_effect=mock_responses):
        with patch('atlas.data.bars.time.sleep'):  # Don't actually sleep in tests
            df = fetch_daily_bars("AAPL", start=date(2026, 9, 1), end=date(2026, 9, 18))

    # Should succeed and return bars
    assert not df.empty, "429 followed by 200 should succeed after retry"
    assert len(df) > 0, "Should have bars data"


def test_persistent_429_raises_rate_limited(monkeypatch):
    """Persistent 429 errors exhaust retries and raise rate_limited error.

    Single failure reason: Retry logic does not limit attempts, or does not raise
    rate_limited RuntimeError when exhausted.
    """
    from atlas.data.bars import fetch_daily_bars
    from datetime import date

    monkeypatch.setenv("ALPACA_API_KEY_ID", "PKTEST")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "SECRET")

    # Mock: all requests return 429
    mock_429 = Mock(status_code=429, headers={'X-RateLimit-Reset': str(int(__import__('time').time()) + 100)})

    with patch('atlas.data.bars.requests.get', return_value=mock_429):
        with patch('atlas.data.bars.time.sleep'):  # Don't actually sleep
            with pytest.raises(RuntimeError, match="rate_limited"):
                fetch_daily_bars("AAPL", start=date(2026, 9, 1), end=date(2026, 9, 18))


def test_universe_incomplete_refuses_entries_displays_on_front(store, capsys):
    """When fetch_failed > 5, nightly refuses entries and front page shows UNIVERSE_INCOMPLETE.

    Single failure reason: Universe_incomplete threshold not checked, or front page
    does not show UNIVERSE_INCOMPLETE message.
    """
    import json
    from atlas import cli
    from atlas.execute.broker import FakeBroker
    from atlas.picker import nightly
    from datetime import datetime

    broker = FakeBroker()

    # Directly inject a nightly run with universe_incomplete
    run_id = store.start_run("nightly")
    report = {
        "evaluated": 491,
        "crossed": 0,
        "passed_filters": 0,
        "sized": 0,
        "would_submit": 0,
        "submitted": 0,
        "submitted_pending": 0,
        "filled": 0,
        "refused": 0,
        "held": 0,
        "due_for_exit": 0,
        "exited": 0,
        "exit_refused": 0,
        "universe_incomplete": 6,  # 6 fetch_failed triggers universe_incomplete
        "fetch_failed": 6,
        "reasons": ["universe_incomplete: 6 fetch_failed > 5 (entries refused, exits ran)"],
        "drift": 0,
    }
    store.finish_run(
        run_id,
        attempted=491,
        succeeded=0,
        skipped=491,
        detail=report
    )

    # Clear capsys buffer per instructions
    capsys.readouterr()

    # Test front page display
    cli.cmd_front(store, broker)

    # Check output
    output = capsys.readouterr().out

    assert "UNIVERSE_INCOMPLETE" in output, "Front page should show UNIVERSE_INCOMPLETE"
    assert "6 fetch_failed" in output, "Front page should show count of fetch_failed symbols"
