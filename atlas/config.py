"""Configuration: where the store lives, and how credentials are found.

Rules enforced here:
  * The live Alpaca base URL appears nowhere in this repository.
  * Credentials come from the environment, or from a chmod-600 file under
    ~/atlas-keys/. They are never logged, printed, or returned in a report.
  * Under pytest, ATLAS_HOME must point inside a temporary directory, or the
    store refuses to open (rule 4: no test may touch a production path).
"""
from __future__ import annotations

import os
import stat
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

PAPER_BASE_URL = "https://paper-api.alpaca.markets"
DATA_BASE_URL = "https://data.alpaca.markets"

KEY_FILE = Path.home() / "atlas-keys" / "alpaca-paper.env"
DEFAULT_HOME = Path.home() / ".atlas"
# U-6: Candidates directory - repo root by default, or ATLAS_CANDIDATES_DIR env var
# Repo root is detected by walking up from __file__ until finding .git/
_repo_root = Path(__file__).parent.parent  # atlas/config.py -> atlas -> repo root
DEFAULT_CANDIDATES_DIR = _repo_root / "candidates"


class ConfigError(RuntimeError):
    pass


def atlas_home() -> Path:
    """Directory holding the derived store and logs.

    Refuses a non-temporary path while pytest is running. PYTEST_CURRENT_TEST is
    set by pytest for the duration of every test; a test that forgets to set
    ATLAS_HOME fails here instead of writing into ~/.atlas.
    """
    raw = os.environ.get("ATLAS_HOME")
    home = Path(raw).expanduser() if raw else DEFAULT_HOME
    if "PYTEST_CURRENT_TEST" in os.environ and not _is_temp(home):
        raise ConfigError(
            f"refusing to use ATLAS_HOME={home} under pytest: tests may only use a "
            f"temporary directory (rule 4)"
        )
    return home


def candidates_dir() -> Path:
    """Directory holding candidate records (one file per candidate per session).

    U-6: Comes from ATLAS_CANDIDATES_DIR env var, or defaults to repo_root/candidates.
    Refuses a non-temporary path while pytest is running (same guard as atlas_home).
    """
    raw = os.environ.get("ATLAS_CANDIDATES_DIR")
    cdir = Path(raw).expanduser() if raw else DEFAULT_CANDIDATES_DIR
    if "PYTEST_CURRENT_TEST" in os.environ and not _is_temp(cdir):
        raise ConfigError(
            f"refusing to use ATLAS_CANDIDATES_DIR={cdir} under pytest: tests may only use a "
            f"temporary directory (rule 4)"
        )
    return cdir


def _is_temp(p: Path) -> bool:
    tmp = Path(tempfile.gettempdir()).resolve()
    try:
        p.resolve().relative_to(tmp)
        return True
    except ValueError:
        return False


@dataclass(frozen=True)
class Credentials:
    key_id: str
    secret: str

    def __repr__(self) -> str:  # never leak
        return "Credentials(key_id=***, secret=***)"

    __str__ = __repr__


def load_credentials(key_file: Path = KEY_FILE) -> Credentials:
    """ALPACA_API_KEY_ID / ALPACA_API_SECRET_KEY from env, else from key_file.

    The key file must have permission bits 600 (owner read/write only) or it is refused.
    """
    key_id = os.environ.get("ALPACA_API_KEY_ID")
    secret = os.environ.get("ALPACA_API_SECRET_KEY")
    if key_id and secret:
        return Credentials(key_id, secret)
    if key_id and not secret:
        raise ConfigError("ALPACA_API_KEY_ID is set but ALPACA_API_SECRET_KEY is missing")
    if secret and not key_id:
        raise ConfigError("ALPACA_API_SECRET_KEY is set but ALPACA_API_KEY_ID is missing")

    # G-4b: Rule 4 guard - refuse real key file under pytest (same guard as atlas_home)
    if "PYTEST_CURRENT_TEST" in os.environ and key_file == KEY_FILE:
        raise ConfigError(
            f"refusing to use real key file {KEY_FILE} under pytest (rule 4)"
        )

    if not key_file.exists():
        raise ConfigError(
            f"no ALPACA_API_KEY_ID/ALPACA_API_SECRET_KEY in environment and {key_file} "
            f"does not exist. Create it with those two lines, then chmod 600."
        )
    perm = stat.S_IMODE(key_file.stat().st_mode)
    if perm & 0o077:
        raise ConfigError(f"{key_file} has permissions {oct(perm)}; must be 600")
    values = _parse_env_file(key_file)
    key_id = values.get("ALPACA_API_KEY_ID")
    secret = values.get("ALPACA_API_SECRET_KEY")
    if not key_id or not secret:
        raise ConfigError(f"{key_file} lacks ALPACA_API_KEY_ID or ALPACA_API_SECRET_KEY")
    return Credentials(key_id, secret)


def _parse_env_file(path: Path) -> dict:
    out = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def redact(text: str, creds: Optional[Credentials]) -> str:
    """Remove credential values from any string that might be logged."""
    if creds is None:
        return text
    for v in (creds.key_id, creds.secret):
        if v:
            text = text.replace(v, "***")
    return text
