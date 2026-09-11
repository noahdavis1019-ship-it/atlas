"""Test nightly crash when market is closed (Clock.timestamp.tzinfo bug)."""
from __future__ import annotations

from atlas.execute.broker import FakeBroker
from atlas.picker import nightly
from atlas.record.store import Store


def test_nightly_when_market_closed_should_not_crash(tmp_path):
    """Nightly scanner must not crash when market is closed.

    V2-013 defect: line 67 of nightly.py crashed with AttributeError
    when clk.is_open=False because Clock.timestamp was a string, not datetime.

    The crash occurred at:
        now = datetime.now(clk.timestamp.tzinfo)
                           ^^^^^^^^^^^^^^^^^^^^
    AttributeError: 'str' object has no attribute 'tzinfo'
    """
    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker()

    # Force market closed state
    broker.is_open = False

    # This should not crash (use dry_run to avoid needing price data)
    report = nightly.nightly_scan(store, broker, dry_run=True)

    # Should either skip (weekend/holiday) or proceed (after-hours)
    # Either way, should return a valid report dict without crashing
    assert isinstance(report, dict)
    assert "evaluated" in report
    assert "reasons" in report
    # Key assertion: no AttributeError crash occurred
