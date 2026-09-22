"""Rule 4: No test may touch real key file or network.

G-4b: Tests touched ~/atlas-keys/alpaca-paper.env and made live calls.
"""
import os
from pathlib import Path

import pytest

from atlas import config


def test_load_credentials_refuses_real_key_file_under_pytest(monkeypatch, tmp_path):
    """G-4b: config.load_credentials refuses real KEY_FILE under pytest (rule 4).

    Tests run with PYTEST_CURRENT_TEST set and no env vars must not read
    ~/atlas-keys/alpaca-paper.env. This is the same guard as atlas_home().
    """
    # Ensure env vars are not set (conftest already does this, but be explicit)
    monkeypatch.delenv("ALPACA_API_KEY_ID", raising=False)
    monkeypatch.delenv("ALPACA_API_SECRET_KEY", raising=False)

    # Attempt to load credentials with real KEY_FILE should raise ConfigError
    with pytest.raises(config.ConfigError, match="rule 4"):
        config.load_credentials()


def test_socket_creation_blocked_under_pytest():
    """G-4b: conftest blocks all socket creation (autouse fixture).

    Any test attempting to open a socket must fail with test name in message.
    """
    import socket

    # Attempt to create socket should raise
    with pytest.raises(RuntimeError, match="test_socket_creation_blocked_under_pytest"):
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)
