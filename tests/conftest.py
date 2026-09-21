"""Rule 4: no test may touch a production path.

Every test gets ATLAS_HOME under a fresh temp directory, credentials cleared
from the environment, and a FakeBroker. atlas.config.atlas_home() independently
refuses a non-temp path while PYTEST_CURRENT_TEST is set, so forgetting this
fixture fails loudly rather than writing into ~/.atlas.
"""
from __future__ import annotations

import os

import pytest

from atlas.execute.broker import FakeBroker
from atlas.record.store import Store


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path, monkeypatch):
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path / "home"))
    # U-6: Set ATLAS_CANDIDATES_DIR to tmp_path for all tests (autouse)
    monkeypatch.setenv("ATLAS_CANDIDATES_DIR", str(tmp_path / "candidates"))
    monkeypatch.delenv("ALPACA_API_KEY_ID", raising=False)
    monkeypatch.delenv("ALPACA_API_SECRET_KEY", raising=False)
    yield


@pytest.fixture
def store() -> Store:
    s = Store()
    yield s
    s.close()


@pytest.fixture
def broker() -> FakeBroker:
    return FakeBroker(cash=2000.0, prices={"SPY": 500.0, "AAPL": 200.0})
