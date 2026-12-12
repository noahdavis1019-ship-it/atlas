"""Rule 4: no test may touch a production path.

Every test gets ATLAS_HOME under a fresh temp directory, credentials cleared
from the environment, and a FakeBroker. atlas.config.atlas_home() independently
refuses a non-temp path while PYTEST_CURRENT_TEST is set, so forgetting this
fixture fails loudly rather than writing into ~/.atlas.
"""
from __future__ import annotations

import os
import socket
from datetime import date

import pytest

from atlas.execute.broker import FakeBroker
from atlas.record.store import Store


# G-4b: Block all network access (rule 4)
_real_socket = socket.socket


def _blocked_socket(*args, **kwargs):
    """Raise with test name when socket is attempted."""
    import sys
    test_name = os.environ.get("PYTEST_CURRENT_TEST", "unknown_test").split("::")[1].split(" ")[0]
    raise RuntimeError(
        f"test {test_name} attempted to open a socket (rule 4: no test may make network calls)"
    )


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path / "home"))
    # U-6: Set ATLAS_CANDIDATES_DIR to tmp_path for all tests (autouse)
    monkeypatch.setenv("ATLAS_CANDIDATES_DIR", str(tmp_path / "candidates"))
    monkeypatch.delenv("ALPACA_API_KEY_ID", raising=False)
    monkeypatch.delenv("ALPACA_API_SECRET_KEY", raising=False)

    # G-4b: Block socket creation for all tests (autouse)
    monkeypatch.setattr(socket, "socket", _blocked_socket)
    yield


@pytest.fixture
def store() -> Store:
    s = Store()
    yield s
    s.close()


@pytest.fixture
def broker() -> FakeBroker:
    return FakeBroker(cash=2000.0, prices={"SPY": 500.0, "AAPL": 200.0})


# A fixed weekday for tests whose fake bars are built with freq='B' up to "today".
# On a weekend, date_range(end=today, freq='B') ends on Friday, so a test that
# asserts "last bar == today", or that feeds a Friday bar into bars.py's
# calendar-day freshness check, fails on Saturdays and Sundays only.
# Thursday 2026-12-10: a business day, so the fake frames end on "today".
FROZEN_TODAY = date(2026, 12, 10)


class _FrozenDate(date):
    @classmethod
    def today(cls):
        return FROZEN_TODAY


@pytest.fixture
def frozen_today(monkeypatch) -> date:
    """Pin date.today() inside atlas.data.bars to FROZEN_TODAY and return it."""
    from atlas.data import bars
    monkeypatch.setattr(bars, "date", _FrozenDate)
    return FROZEN_TODAY
