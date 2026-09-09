"""Nightly automation via launchd (macOS) — Phase 2.

Schedule atlas nightly to run daily at 6 PM ET on trading days.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Dict

from atlas import config


SCHEDULE_HOUR = 18  # 6 PM local time (assumes Mac is in ET or user manages TZ)
PLIST_NAME = "com.atlas.nightly"


def _plist_path() -> Path:
    """User's LaunchAgents directory."""
    return Path.home() / "Library" / "LaunchAgents" / f"{PLIST_NAME}.plist"


def _atlas_bin() -> str:
    """Path to atlas CLI executable (assumes global alias or venv)."""
    # Find the atlas command - check if it's in PATH via the alias
    # or use the venv's python -m atlas.cli
    venv_python = Path(sys.executable)
    if venv_python.exists():
        return str(venv_python)
    return "python3"


def _plist_content() -> str:
    """Generate launchd plist XML for daily nightly runs.

    Runs daily at 6 PM local time.
    Logs to $ATLAS_HOME/logs/nightly.log and nightly.err
    """
    atlas_home = config.atlas_home()
    log_dir = atlas_home / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    python_bin = _atlas_bin()

    # Use python -m atlas.cli nightly to ensure venv is used
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{PLIST_NAME}</string>

    <key>ProgramArguments</key>
    <array>
        <string>{python_bin}</string>
        <string>-m</string>
        <string>atlas.cli</string>
        <string>nightly</string>
    </array>

    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>{SCHEDULE_HOUR}</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>

    <key>StandardOutPath</key>
    <string>{log_dir}/nightly.log</string>

    <key>StandardErrorPath</key>
    <string>{log_dir}/nightly.err</string>

    <key>RunAtLoad</key>
    <false/>
</dict>
</plist>
"""


def install() -> Dict:
    """Install launchd job for daily nightly runs.

    Returns:
        Report dict with success status and messages
    """
    plist_path = _plist_path()

    # Ensure LaunchAgents directory exists
    plist_path.parent.mkdir(parents=True, exist_ok=True)

    # Write plist file
    plist_path.write_text(_plist_content())

    # Load the job
    try:
        subprocess.run(["launchctl", "load", str(plist_path)], check=True, capture_output=True)
        return {
            "ok": True,
            "message": f"Installed {PLIST_NAME} → runs daily at {SCHEDULE_HOUR}:00",
            "plist": str(plist_path),
        }
    except subprocess.CalledProcessError as e:
        return {
            "ok": False,
            "message": f"launchctl load failed: {e.stderr.decode()}",
            "plist": str(plist_path),
        }


def uninstall() -> Dict:
    """Uninstall launchd job.

    Returns:
        Report dict with success status and messages
    """
    plist_path = _plist_path()

    if not plist_path.exists():
        return {
            "ok": True,
            "message": f"{PLIST_NAME} not installed",
        }

    # Unload the job
    try:
        subprocess.run(["launchctl", "unload", str(plist_path)], check=False, capture_output=True)
    except Exception:
        pass  # Unload may fail if not loaded, that's fine

    # Remove plist file
    plist_path.unlink()

    return {
        "ok": True,
        "message": f"Uninstalled {PLIST_NAME}",
    }


def status() -> Dict:
    """Check if launchd job is installed and loaded.

    Returns:
        Report dict with installation status
    """
    plist_path = _plist_path()

    if not plist_path.exists():
        return {
            "installed": False,
            "loaded": False,
            "message": "Not installed",
        }

    # Check if loaded
    try:
        result = subprocess.run(
            ["launchctl", "list", PLIST_NAME],
            check=False,
            capture_output=True,
            text=True
        )
        loaded = result.returncode == 0

        return {
            "installed": True,
            "loaded": loaded,
            "message": f"Installed at {plist_path}, {'loaded' if loaded else 'not loaded'}",
            "schedule": f"Daily at {SCHEDULE_HOUR}:00",
        }
    except Exception as e:
        return {
            "installed": True,
            "loaded": False,
            "message": f"Installed but launchctl check failed: {e}",
        }
