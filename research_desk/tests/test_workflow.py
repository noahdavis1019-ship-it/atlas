"""The data cache must actually save. actions/cache rejects paths containing '.' or '..'
(it logged a warning and saved nothing on every run until 2026-12-12), so every build
re-downloaded all data and only ~6000 of ~11700 events were ever built."""
from __future__ import annotations

from pathlib import Path

import yaml

WF = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "research_desk.yml"


def _steps():
    wf = yaml.safe_load(WF.read_text())
    job = next(iter(wf["jobs"].values()))
    return job, job["steps"]


def test_cache_paths_are_absolute_and_match_rd_home():
    job, steps = _steps()
    rd_home = job["env"]["RD_HOME"]
    caches = [s for s in steps if str(s.get("uses", "")).startswith("actions/cache")]
    assert len(caches) == 2
    for s in caches:
        p = s["with"]["path"]
        assert ".." not in p and "/./" not in p, p
        assert p == rd_home
    assert ".." not in rd_home and rd_home.startswith("/")
    assert "${{" not in rd_home  # job-level env cannot use the runner context


def test_option_step_cap_fits_inside_job_timeout():
    # Worst case seen: ~150 min for the rest of the build (6000 minute files). A cancelled job loses its commit.
    from research_desk import config
    job, _ = _steps()
    assert config.OPTION_FLOW_MAX_MINUTES + 150 <= job["timeout-minutes"]


def test_commit_step_grades_the_bias_tree_and_keeps_its_table():
    _, steps = _steps()
    run = next(s for s in steps if s.get("name") == "Commit research outputs")["run"]
    assert "daily_discovery.csv.gz" in run
    for w in ("discovery", "validation", "holdout"):
        assert f"evaluate --window {w} --full --stage bias" in run
    assert "seed --stage bias" in run and "report --stage bias" in run
