"""Rule 4 and credential hygiene."""
import os
from pathlib import Path

import pytest

from atlas import config


def test_non_temp_home_refused_under_pytest(monkeypatch, tmp_path):
    monkeypatch.setenv("ATLAS_HOME", str(Path.home() / ".atlas"))
    with pytest.raises(config.ConfigError, match="rule 4"):
        config.atlas_home()


def test_temp_home_allowed(tmp_path, monkeypatch):
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path / "h"))
    assert config.atlas_home() == tmp_path / "h"


def test_live_url_absent_from_source():
    root = Path(__file__).resolve().parents[1] / "atlas"
    for p in root.rglob("*.py"):
        text = p.read_text()
        assert "api.alpaca.markets" not in text.replace("paper-api.alpaca.markets", "").replace("data.alpaca.markets", ""), p


def test_banned_words_absent_from_source():
    """GLOSSARY banned words may not appear as identifiers in code."""
    import re
    root = Path(__file__).resolve().parents[1] / "atlas"
    banned = re.compile(r"\b(book|interval|mode|live|unknown|ledger|journal|attestation|quarantine|reconstruct)\b")
    hits = []
    for p in root.rglob("*.py"):
        for i, line in enumerate(p.read_text().splitlines(), 1):
            code = line.split("#", 1)[0]
            if '"""' in line or line.strip().startswith(("*", '"', "'")):
                continue  # docstrings and prose may explain the ban
            if banned.search(code):
                hits.append(f"{p.name}:{i}: {line.strip()}")
    assert not hits, "\n".join(hits)


def test_key_file_must_be_600(tmp_path):
    kf = tmp_path / "k.env"
    kf.write_text("ALPACA_API_KEY_ID=a\nALPACA_API_SECRET_KEY=b\n")
    kf.chmod(0o644)
    with pytest.raises(config.ConfigError, match="600"):
        config.load_credentials(kf)
    kf.chmod(0o600)
    c = config.load_credentials(kf)
    assert c.key_id == "a" and c.secret == "b"


def test_credentials_never_repr():
    c = config.Credentials("PKXXXX", "SECRETYYY")
    assert "PKXXXX" not in repr(c) and "SECRETYYY" not in str(c)
    assert config.redact("err PKXXXX / SECRETYYY", c) == "err *** / ***"


def test_missing_key_file_message(tmp_path):
    with pytest.raises(config.ConfigError, match="does not exist"):
        config.load_credentials(tmp_path / "nope.env")


def test_env_vars_used_when_both_set(monkeypatch):
    """G-1: env vars set -> used"""
    monkeypatch.setenv("ALPACA_API_KEY_ID", "PKENV123")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "SECRETENV456")
    c = config.load_credentials()
    assert c.key_id == "PKENV123"
    assert c.secret == "SECRETENV456"


def test_env_var_partial_raises_naming_missing(monkeypatch, tmp_path):
    """G-1: one set, one missing -> ConfigError naming the missing variable"""
    kf = tmp_path / "k.env"
    kf.write_text("ALPACA_API_KEY_ID=fromfile\nALPACA_API_SECRET_KEY=fromfile\n")
    kf.chmod(0o600)

    # Only key_id set
    monkeypatch.setenv("ALPACA_API_KEY_ID", "PKENV")
    with pytest.raises(config.ConfigError, match="ALPACA_API_SECRET_KEY"):
        config.load_credentials(kf)

    # Only secret set
    monkeypatch.delenv("ALPACA_API_KEY_ID")
    monkeypatch.setenv("ALPACA_API_SECRET_KEY", "SECRET")
    with pytest.raises(config.ConfigError, match="ALPACA_API_KEY_ID"):
        config.load_credentials(kf)


def test_neither_env_var_uses_file_with_strict_mode(monkeypatch, tmp_path):
    """G-1: neither set -> file path, still refuses a mode-644 file"""
    monkeypatch.delenv("ALPACA_API_KEY_ID", raising=False)
    monkeypatch.delenv("ALPACA_API_SECRET_KEY", raising=False)

    kf = tmp_path / "k.env"
    kf.write_text("ALPACA_API_KEY_ID=a\nALPACA_API_SECRET_KEY=b\n")
    kf.chmod(0o644)
    with pytest.raises(config.ConfigError, match="600"):
        config.load_credentials(kf)

    kf.chmod(0o600)
    c = config.load_credentials(kf)
    assert c.key_id == "a" and c.secret == "b"
