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
