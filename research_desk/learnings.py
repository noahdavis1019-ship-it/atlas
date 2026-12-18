"""What worked and what didn't: one page across every stage's tree (reports/learnings.md).

Noah, 2026-12-18: "this is a decision tree, a learning model ... find out what worked and what
didn't, and take what we can use." Each node lands in one section:
  Worked      holdout_pass: positive in discovery, validation and the untouched holdout
  Failed      passed discovery (t_day >= 2), then failed validation or holdout: a mirage
  Dead ends   the most negative discovery roots and splits: what not to trade
Numbers are net mean bps per trade / t on daily-clustered returns / trades, per window.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

from research_desk import config

DEAD_T = -2.0   # a split this far below zero is a reliable loser, worth knowing
DEAD_MAX = 10   # most negative ten, so the page stays short
QC_VERDICTS = "qc_verdicts.md"  # hand-written by the desks, appended as is


def _nodes(path: Path):
    t = json.loads(Path(path).read_text())
    if isinstance(t, dict):
        t = t.get("nodes", t)
        t = list(t.values()) if isinstance(t, dict) else t
    return t


def _w(n, window):
    return ((n.get("results") or {}).get(window) or {}).get("node") or {}


def _fmt(x):
    return f"{x['mean_bps']:+.1f} / {x.get('t_day', 0):.2f} / {x['n']}" if x.get("n") else "-"


def _row(stage, n):
    return (f"| {stage} | {n['id']} | {n['side']} {n['decision']} {n['hold']} | `{n['filter'][:90]}` | "
            f"{_fmt(_w(n, 'discovery'))} | {_fmt(_w(n, 'validation'))} | {_fmt(_w(n, 'holdout'))} |")


HEAD = "| stage | node | trade | condition | discovery | validation | holdout |\n|---|---|---|---|---|---|---|"


def render(trees: Dict[str, Path]) -> str:
    worked, failed, dead = [], [], []
    for stage, p in trees.items():
        if not Path(p).exists():
            continue
        for n in _nodes(p):
            d = _w(n, "discovery")
            if n.get("status") == "holdout_pass":
                worked.append((-_w(n, "holdout").get("t_day", 0), _row(stage, n)))
            elif n.get("status") in ("failed_validation", "holdout_fail"):
                failed.append((-d.get("t_day", 0), _row(stage, n)))
            elif d.get("n") and d.get("t_day", 0) <= DEAD_T:
                dead.append((d["t_day"], _row(stage, n)))
    out = ["# What worked and what didn't", "",
           "Net mean bps per trade / t (daily-clustered) / trades. Discovery 2024-01 to 2025-06, "
           "validation 2025-07 to 2025-12, holdout 2026 on; a node sees the holdout once.", "",
           "## Worked (passed the untouched holdout)", "", HEAD]
    out += [r for _, r in sorted(worked)] or ["| - | none yet | | | | | |"]
    out += ["", "## Failed (looked good in discovery, did not repeat)", "", HEAD]
    out += [r for _, r in sorted(failed)] or ["| - | none | | | | | |"]
    out += ["", "## Dead ends (reliable losers in discovery)", "", HEAD]
    out += [r for _, r in sorted(dead)[:DEAD_MAX]] or ["| - | none | | | | | |"]
    # Hand-written QC verdicts (reports/qc_verdicts.md): strategies tested on the real vehicle
    # live outside the trees, so the desks write them there and this page carries them unchanged.
    v = config.PKG_DIR / "reports" / QC_VERDICTS
    if v.exists():
        out += ["", v.read_text().rstrip()]
    return "\n".join(out) + "\n"


def write() -> Path:
    trees = {"entry": config.TREE_FILE, "bias": config.BIAS_TREE_FILE, "scalp": config.SCALP_TREE_FILE,
             "proxy": config.PROXY_TREE_FILE, "penny": config.PENNY_TREE_FILE,
             "events": config.EVENTS_TREE_FILE, "every": config.EVERY_TREE_FILE}
    p = config.PKG_DIR / "reports" / "learnings.md"
    p.write_text(render(trees))
    return p


if __name__ == "__main__":
    print(write())
