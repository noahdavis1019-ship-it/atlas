"""Tests for atlas.config module - rule 4 guards."""
import pytest

from atlas.config import ConfigError, candidates_dir


def test_candidates_dir_refuses_production_path_under_pytest(monkeypatch):
    """U-6: candidates_dir() refuses non-temp path when PYTEST_CURRENT_TEST is set.

    This test guards rule 4: no test may touch a production path.

    Single failure reason: If this test fails, the guard (lines 59-63 in config.py)
    is missing or broken, and tests could write to repo's candidates/ directory.
    """
    # Set ATLAS_CANDIDATES_DIR to a production path (not in temp)
    monkeypatch.setenv("ATLAS_CANDIDATES_DIR", "/candidates")

    # PYTEST_CURRENT_TEST is already set by pytest (autouse fixture in conftest.py)
    # Calling candidates_dir() should raise ConfigError
    with pytest.raises(ConfigError, match="refusing to use ATLAS_CANDIDATES_DIR=/candidates under pytest"):
        candidates_dir()
