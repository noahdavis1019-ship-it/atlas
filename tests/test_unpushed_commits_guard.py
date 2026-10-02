"""T-5: Test unpushed commits guard (G-9e defect prevention).

The unpushed commits guard at atlas/cli.py:436-504 prevents running `atlas nightly`
when HEAD is ahead of origin/main. This test verifies the guard works.

G-9e defect: 7 commits sat unpushed for a week. Every local session printed
`git status --porcelain` clean, but cloud ran commit 7984cde while laptop ran 88797bf.
The cloud executed the PRE-M-1 ranking rule (2.11 sigma worse than random) while
the laptop thought it was running M-1 random selection.

The guard (U-2 hardened version):
1. Skips in CI environments (ATLAS_CI=1 or GITHUB_ACTIONS=true)
2. Skips if not a git repo or no origin/main ref (check is meaningless)
3. Fetches origin to get latest remote state (10-second timeout per U-3)
4. Compares HEAD to origin/main
5. If HEAD is ahead (has commits origin/main doesn't), REFUSES with exit code 3
6. If fetch fails or times out, REFUSES with exit code 3 (unperformed check ≠ passed check)

This test verifies the guard detects unpushed commits and distinguishes SKIP vs REFUSE cases.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from atlas.cli import _check_unpushed_commits


def test_t5_unpushed_commits_guard_blocks_when_head_ahead():
    """T-5: Guard blocks execution when HEAD is ahead of origin/main.

    Single failure reason: Guard not enforcing or bypassed.

    Simulates:
    - HEAD at commit abc1234
    - origin/main at commit def5678 (HEAD is 2 commits ahead)
    - Guard must exit with code 3

    This prevents the G-9e scenario: local runs with unpushed commits while
    cloud runs old code.
    """
    # Mock git commands to simulate HEAD ahead of origin/main
    def mock_run(cmd, **kwargs):
        if cmd == ["git", "rev-parse", "--git-dir"]:
            # We're in a git repo
            return Mock(returncode=0, stdout=".git\n", stderr="")
        elif cmd == ["git", "rev-parse", "--verify", "origin/main"]:
            # origin/main ref exists
            return Mock(returncode=0, stdout="def5678901234\n", stderr="")
        elif cmd == ["git", "fetch", "origin", "--quiet"]:
            # Fetch succeeds
            return Mock(returncode=0, stdout="", stderr="")
        elif cmd == ["git", "rev-parse", "HEAD", "origin/main"]:
            # HEAD is abc1234, origin/main is def5678 (HEAD ahead)
            return Mock(returncode=0, stdout="abc1234567890\ndef5678901234\n", stderr="")
        elif cmd == ["git", "rev-list", "origin/main..HEAD"]:
            # 2 commits in HEAD not in origin/main
            return Mock(returncode=0, stdout="abc1234567890\n123456789abc\n", stderr="")
        return Mock(returncode=1, stdout="", stderr="unknown command")

    with patch("os.getenv", return_value=None):  # Not in CI
        with patch("subprocess.run", side_effect=mock_run):
            with pytest.raises(SystemExit) as exc_info:
                _check_unpushed_commits()

            # Must exit with code 3 (unpushed commits detected)
            assert exc_info.value.code == 3


def test_t5_unpushed_commits_guard_allows_when_head_matches():
    """T-5: Guard allows execution when HEAD matches origin/main.

    Single failure reason: Guard falsely blocks when HEAD is current.

    Simulates:
    - HEAD at commit abc1234
    - origin/main at commit abc1234 (same)
    - Guard must allow execution (no SystemExit)

    This is the normal case after a successful push.
    """
    # Mock git commands to simulate HEAD matching origin/main
    def mock_run(cmd, **kwargs):
        if cmd == ["git", "rev-parse", "--git-dir"]:
            # We're in a git repo
            return Mock(returncode=0, stdout=".git\n", stderr="")
        elif cmd == ["git", "rev-parse", "--verify", "origin/main"]:
            # origin/main ref exists
            return Mock(returncode=0, stdout="abc1234567890\n", stderr="")
        elif cmd == ["git", "fetch", "origin", "--quiet"]:
            return Mock(returncode=0, stdout="", stderr="")
        elif cmd == ["git", "rev-parse", "HEAD", "origin/main"]:
            # HEAD and origin/main are the same
            return Mock(returncode=0, stdout="abc1234567890\nabc1234567890\n", stderr="")
        return Mock(returncode=1, stdout="", stderr="unknown command")

    with patch("os.getenv", return_value=None):  # Not in CI
        with patch("subprocess.run", side_effect=mock_run):
            # Should not raise SystemExit
            _check_unpushed_commits()  # No exception = success


def test_u2_guard_skips_in_ci_environment_atlas_ci():
    """U-2: Guard skips when ATLAS_CI=1 (CI environment).

    Single failure reason: Guard attempts check in CI where it's meaningless.

    The guard must skip in CI environments where the checkout is detached and
    origin/main ref may not exist. ATLAS_CI=1 signals this case.
    """
    with patch("os.getenv") as mock_getenv:
        # ATLAS_CI=1 signals CI environment
        def getenv_side_effect(key):
            if key == "ATLAS_CI":
                return "1"
            return None
        mock_getenv.side_effect = getenv_side_effect

        # Should not raise SystemExit, should print skip message
        _check_unpushed_commits()  # No exception = skipped


def test_u2_guard_skips_in_ci_environment_github_actions():
    """U-2: Guard skips when GITHUB_ACTIONS=true (GitHub Actions runner).

    Single failure reason: Guard attempts check in GitHub Actions where it's meaningless.

    GitHub Actions sets GITHUB_ACTIONS=true. The guard must recognize this and skip.
    """
    with patch("os.getenv") as mock_getenv:
        # GITHUB_ACTIONS=true signals GitHub Actions runner
        def getenv_side_effect(key):
            if key == "GITHUB_ACTIONS":
                return "true"
            return None
        mock_getenv.side_effect = getenv_side_effect

        # Should not raise SystemExit, should print skip message
        _check_unpushed_commits()  # No exception = skipped


def test_u2_guard_skips_when_not_git_repo():
    """U-2: Guard skips when not in a git repository.

    Single failure reason: Guard attempts check when git is unavailable.

    When `git rev-parse --git-dir` fails (not a git repo), the guard must skip.
    This is a SKIP case, not a REFUSE case, because the check is meaningless
    outside a git repo.
    """
    def mock_run(cmd, **kwargs):
        if cmd == ["git", "rev-parse", "--git-dir"]:
            # Not a git repository
            raise subprocess.CalledProcessError(128, cmd, stderr="fatal: not a git repository")
        return Mock(returncode=1, stdout="", stderr="unknown command")

    with patch("os.getenv", return_value=None):  # Not in CI
        with patch("subprocess.run", side_effect=mock_run):
            # Should not raise SystemExit, should print skip message
            _check_unpushed_commits()  # No exception = skipped


def test_u2_guard_skips_when_no_origin_main_ref():
    """U-2: Guard skips when origin/main ref doesn't exist.

    Single failure reason: Guard attempts check when origin/main ref unavailable.

    When `git rev-parse --verify origin/main` fails (no origin/main ref), the
    guard must skip. This happens in fresh clones or detached checkouts.
    This is a SKIP case because the check is meaningless without a remote ref.
    """
    def mock_run(cmd, **kwargs):
        if cmd == ["git", "rev-parse", "--git-dir"]:
            # We're in a git repo
            return Mock(returncode=0, stdout=".git\n", stderr="")
        elif cmd == ["git", "rev-parse", "--verify", "origin/main"]:
            # origin/main ref doesn't exist
            raise subprocess.CalledProcessError(1, cmd, stderr="fatal: needed a single revision")
        return Mock(returncode=1, stdout="", stderr="unknown command")

    with patch("os.getenv", return_value=None):  # Not in CI
        with patch("subprocess.run", side_effect=mock_run):
            # Should not raise SystemExit, should print skip message
            _check_unpushed_commits()  # No exception = skipped


def test_u2_guard_refuses_on_fetch_timeout():
    """U-2/U-3: Guard refuses when git fetch times out.

    Single failure reason: Guard proceeds after timeout (fails open).

    When `git fetch origin` times out (after 10 seconds per U-3), the check
    could not be performed. An unperformed check is not a passed check.
    The guard must REFUSE (exit 3), not proceed.
    """
    def mock_run(cmd, **kwargs):
        if cmd == ["git", "rev-parse", "--git-dir"]:
            return Mock(returncode=0, stdout=".git\n", stderr="")
        elif cmd == ["git", "rev-parse", "--verify", "origin/main"]:
            return Mock(returncode=0, stdout="abc1234567890\n", stderr="")
        elif cmd == ["git", "fetch", "origin", "--quiet"]:
            # Fetch times out after 10 seconds
            raise subprocess.TimeoutExpired(cmd, timeout=10)
        return Mock(returncode=1, stdout="", stderr="unknown command")

    with patch("os.getenv", return_value=None):  # Not in CI
        with patch("subprocess.run", side_effect=mock_run):
            with pytest.raises(SystemExit) as exc_info:
                _check_unpushed_commits()

            # Must exit with code 3 (check could not be performed, REFUSE)
            assert exc_info.value.code == 3


def test_u2_guard_refuses_on_fetch_network_failure():
    """U-2: Guard refuses when git fetch fails (network, auth, DNS, etc.).

    Single failure reason: Guard proceeds after fetch failure (fails open).

    When `git fetch origin` fails for any reason (network, auth, DNS timeout),
    the check could not be performed. An unperformed check is not a passed check.
    The guard must REFUSE (exit 3), not proceed.

    This is a REFUSE case, not a SKIP case, because we verified we're in a git
    repo with an origin/main ref, but the fetch failed. The check is meaningful
    but could not be completed.
    """
    def mock_run(cmd, **kwargs):
        if cmd == ["git", "rev-parse", "--git-dir"]:
            return Mock(returncode=0, stdout=".git\n", stderr="")
        elif cmd == ["git", "rev-parse", "--verify", "origin/main"]:
            return Mock(returncode=0, stdout="abc1234567890\n", stderr="")
        elif cmd == ["git", "fetch", "origin", "--quiet"]:
            # Fetch fails (network error, auth failure, etc.)
            raise subprocess.CalledProcessError(1, cmd, stderr="fatal: unable to access 'https://github.com/...': Could not resolve host")
        return Mock(returncode=1, stdout="", stderr="unknown command")

    with patch("os.getenv", return_value=None):  # Not in CI
        with patch("subprocess.run", side_effect=mock_run):
            with pytest.raises(SystemExit) as exc_info:
                _check_unpushed_commits()

            # Must exit with code 3 (check could not be performed, REFUSE)
            assert exc_info.value.code == 3


def test_t5_guard_location_cannot_be_bypassed():
    """T-5: Verify guard is in cmd_nightly before any work.

    Single failure reason: Guard moved or called after work starts.

    The guard must be at atlas/cli.py:515 (immediately after docstring, before
    start_run). This location cannot be bypassed because:
    - Every nightly execution (local and cloud) calls cmd_nightly
    - Guard runs before start_run (no store writes if blocked)
    - Guard runs before broker calls (no Alpaca interaction if blocked)
    - Bypassing requires not calling cmd_nightly (bypasses entire CLI)

    This test verifies the guard is in the right location by inspecting the source.
    """
    cli_path = Path(__file__).parent.parent / "atlas" / "cli.py"
    source = cli_path.read_text()

    # Find cmd_nightly function
    cmd_nightly_start = source.find("def cmd_nightly(")
    assert cmd_nightly_start > 0, "cmd_nightly not found in cli.py"

    # Find the guard call (should be first non-comment line after docstring)
    guard_call = "_check_unpushed_commits()"
    guard_position = source.find(guard_call, cmd_nightly_start)
    assert guard_position > 0, "_check_unpushed_commits() not called in cmd_nightly"

    # Find start_run call (should be AFTER guard)
    start_run_position = source.find('store.start_run("nightly")', cmd_nightly_start)
    assert start_run_position > 0, "start_run not found in cmd_nightly"

    # Verify guard comes BEFORE start_run
    assert guard_position < start_run_position, \
        "Guard must be called BEFORE start_run (guard is bypassed if it runs after work starts)"

    # Find broker usage (nightly_scan call) - should be AFTER guard
    nightly_scan_position = source.find("nightly.nightly_scan(", cmd_nightly_start)
    assert nightly_scan_position > 0, "nightly_scan not found in cmd_nightly"

    # Verify guard comes BEFORE nightly_scan
    assert guard_position < nightly_scan_position, \
        "Guard must be called BEFORE nightly_scan (guard is bypassed if it runs after scanner starts)"

    print("✅ T-5: Guard location verified")
    print(f"   cmd_nightly starts at char {cmd_nightly_start}")
    print(f"   _check_unpushed_commits() at char {guard_position}")
    print(f"   start_run() at char {start_run_position}")
    print(f"   nightly_scan() at char {nightly_scan_position}")
    print(f"   Guard runs BEFORE start_run and nightly_scan (cannot be bypassed)")
