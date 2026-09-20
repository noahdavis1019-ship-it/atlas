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


def test_nightly_when_broker_fails_records_broker_unreachable(tmp_path):
    """cmd_nightly() must record broker_unreachable when BrokerError raised.

    V2-022: Split broker_unreachable (network/DNS/connection failure) from
    crashed (logic errors, bugs). BrokerError indicates infrastructure failure,
    not a code defect, so it should be recorded as "BROKER_UNREACHABLE" not "CRASHED".

    Expected behavior:
    - cmd_nightly() catches BrokerError
    - Records reason "broker_unreachable: <message>" in run.detail
    - Prints "[nightly] BROKER_UNREACHABLE: <message>" not CRASHED
    - Finishes the run record (so store.runs() shows the failure)
    - Returns nonzero exit code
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
    assert exit_code != 0, "cmd_nightly() must return nonzero when broker unreachable"

    # The run should be recorded with broker_unreachable reason
    runs = store.runs("nightly")
    assert len(runs) == 1, "Run must be recorded even when broker fails"

    run = runs[0]
    import json
    detail = json.loads(run["detail"])
    assert "reasons" in detail, "Run detail must contain reasons field"
    assert any("broker_unreachable" in r for r in detail["reasons"]), \
        f"Reasons must contain broker_unreachable, got: {detail['reasons']}"


def test_nightly_when_logic_error_records_crashed(tmp_path):
    """cmd_nightly() must record crashed when generic Exception raised.

    V2-022: Generic exceptions (logic errors, bugs, unexpected failures) should
    be recorded as "crashed" to distinguish from infrastructure failures.

    Expected behavior:
    - cmd_nightly() catches Exception
    - Records reason "crashed: <ExceptionType>: <message>" in run.detail
    - Prints "[nightly] CRASHED: <ExceptionType>: <message>"
    - Finishes the run record
    - Returns nonzero exit code
    """
    store = Store(tmp_path / "test.sqlite")

    # Create a broker that raises a logic error
    class CrashingBroker(FakeBroker):
        def clock(self):
            raise ValueError("Unexpected value in clock logic")

    broker = CrashingBroker()

    # cmd_nightly() should NOT crash - it should catch the error and record it
    exit_code = cli.cmd_nightly(store, broker, dry_run=True)

    # Should return nonzero to indicate failure
    assert exit_code != 0, "cmd_nightly() must return nonzero when crashed"

    # The run should be recorded with crashed reason
    runs = store.runs("nightly")
    assert len(runs) == 1, "Run must be recorded even when crashed"

    run = runs[0]
    import json
    detail = json.loads(run["detail"])
    assert "reasons" in detail, "Run detail must contain reasons field"
    assert any("crashed" in r and "ValueError" in r for r in detail["reasons"]), \
        f"Reasons must contain crashed with ValueError, got: {detail['reasons']}"


def test_nightly_reraises_not_implemented_error(tmp_path):
    """cmd_nightly() must re-raise NotImplementedError (cross-strategy guard).

    V2-022: NotImplementedError signals a cross-strategy guard that should never
    be swallowed. It indicates the strategy doesn't support a feature, not a
    transient failure or bug.

    Expected behavior:
    - NotImplementedError propagates to the caller
    - Run is started but never finished (exception escapes before finish_run)
    """
    store = Store(tmp_path / "test.sqlite")

    # Create a broker that raises NotImplementedError
    class GuardedBroker(FakeBroker):
        def clock(self):
            raise NotImplementedError("This strategy does not support shorting")

    broker = GuardedBroker()

    # cmd_nightly() should re-raise NotImplementedError
    import pytest
    with pytest.raises(NotImplementedError, match="shorting"):
        cli.cmd_nightly(store, broker, dry_run=True)

    # Run is started but never finished (finish_run() is not called)
    # This is expected - the exception escapes before the happy path completes
