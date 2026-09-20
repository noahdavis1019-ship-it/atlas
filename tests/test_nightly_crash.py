"""Test nightly crash when market is closed (Clock.timestamp.tzinfo bug)."""
from __future__ import annotations

from atlas.execute.broker import FakeBroker
from atlas.execute.types import BrokerError
from atlas.picker import nightly
from atlas.record.store import Store
from atlas import cli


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


def test_nightly_when_broker_fails_should_not_crash(tmp_path):
    """cmd_nightly() must not crash when broker.clock() raises BrokerError.

    V2-020 defect: cmd_nightly() has no try/except around nightly_scan().
    When broker.clock() raises BrokerError (network failure, DNS error),
    the exception propagates to main(), crashes the CLI, and the run record
    is never finished.

    Crash pattern (4 sites in nightly.py):
      - Line 94: broker.clock() — CRASHES HERE on network failure
      - Line 132: broker.account()
      - Line 133: broker.positions()
      - Line 189: broker.positions()

    Full traceback from 2026-09-20 09:35:43 ET:
      File "/Users/noahdavis/Projects/atlas/atlas/cli.py", line 230, in cmd_nightly
        report = nightly.nightly_scan(store, broker, dry_run=dry_run)
      File "/Users/noahdavis/Projects/atlas/atlas/picker/nightly.py", line 94
        clk = broker.clock()
      atlas.execute.types.BrokerError: GET /v2/clock -> [Errno 8] nodename nor servname provided, or not known

    Expected behavior:
    - cmd_nightly() catches the error
    - Records crash in run.detail with error message
    - Finishes the run record (so store.runs() shows the crash)
    - Returns nonzero exit code
    - atlas front displays CRASHED status
    """
    store = Store(tmp_path / "test.sqlite")

    # Create a broker that raises BrokerError on clock()
    class FailingBroker(FakeBroker):
        def clock(self):
            raise BrokerError("GET /v2/clock -> [Errno 8] nodename nor servname provided, or not known")

    broker = FailingBroker()

    # cmd_nightly() should NOT crash - it should catch the error and record it
    exit_code = cli.cmd_nightly(store, broker, dry_run=True)

    # Should return nonzero to indicate failure
    assert exit_code != 0, "cmd_nightly() must return nonzero when broker fails"

    # The run should be recorded with crash details
    runs = store.runs("nightly")
    assert len(runs) == 1, "Run must be recorded even when broker fails"

    run = runs[0]
    import json
    detail = json.loads(run["detail"])
    assert "error" in detail, "Run detail must contain error field"
    assert "BrokerError" in detail["error"] or "Errno 8" in detail["error"], \
        f"Run detail must capture the broker error message, got: {detail['error']}"
