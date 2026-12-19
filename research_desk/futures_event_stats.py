"""Pre-registered analysis of the intraday desk's non-equity futures event screen
(reports/futures_events_prereg_2026-12-19.md, approved 2026-12-19). One definition for every
family's QC algorithm (uploaded by run_qc) and for local checks; pure pandas / numpy.

rows: one dict per trade with rule (e.g. 'T1'), date, gross (bps, signed by the rule's side),
cost (round-trip bps charged to that row), ctl (True for the rule's pre-registered control row:
same window on non-event days), and optional group (a context split reported beside the verdict,
never a gate: e.g. T1/T2 clusters with a 10y or 30y auction).
Step 1 prints each rule's trade count and drops rules under MIN_N as underpowered before any return;
step 2 scores the rest against the gates and the control mean.
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

MIN_N = 30
T_MIN = 2.0
MID = pd.Timestamp("2024-09-15")
CRASH = (pd.Timestamp("2025-03-01"), pd.Timestamp("2025-04-30"))


def _one(r, d):
    s = pd.DataFrame({"r": np.asarray(r, float), "d": np.asarray(d)}).dropna()
    if len(s) < 2:
        return len(s), float("nan"), float("nan")
    dm = s.groupby("d").r.mean()
    sd = dm.std(ddof=1)
    return len(s), float(s.r.mean()), float(dm.mean() / (sd / np.sqrt(len(dm))) if len(dm) > 1 and sd > 0 else float("nan"))


def score(net, dates):
    d = pd.Series(pd.to_datetime(np.asarray(dates)))
    x = pd.Series(np.asarray(net, float))
    e = (d < CRASH[0]) | (d > CRASH[1])
    return _one(x, d), _one(x[d < MID], d[d < MID])[1], _one(x[d >= MID], d[d >= MID])[1], _one(x[e], d[e])


def passes(a, h1, h2, ex, control):
    return (a[0] >= MIN_N and a[2] >= T_MIN and h1 > 0 and h2 > 0 and ex[1] > 0 and ex[2] >= T_MIN
            and a[1] > control)


def analyze(rows: List[Dict], rules: List[str]) -> List[str]:
    df = pd.DataFrame(rows) if rows else pd.DataFrame(columns=["rule", "date", "gross", "cost", "ctl"])
    if "group" not in df:
        df["group"] = None
    df["net"] = df.gross.astype(float) - df.cost.astype(float)
    lines = [f"rows {len(df)} event rows {int((~df.ctl.astype(bool)).sum()) if len(df) else 0}",
             f"step 1: trade counts (MIN_N = {MIN_N})"]
    ok = {}
    for r in rules:
        n = int(((df.rule == r) & ~df.ctl.astype(bool)).sum() if len(df) else 0)
        ok[r] = n >= MIN_N
        lines.append(f"N {r}: n={n}" + ("" if ok[r] else " UNDERPOWERED (dropped, not dead)"))
    lines.append("step 2: net bps, gate n>=30 t_day>=2 halves>0 ex-crash>0&t>=2 beats control")
    for r in rules:
        if not ok[r]:
            continue
        ev = df[(df.rule == r) & ~df.ctl.astype(bool)].dropna(subset=["net"])
        ct = df[(df.rule == r) & df.ctl.astype(bool)].dropna(subset=["net"])
        cm = float(ct.net.mean()) if len(ct) else 0.0
        a, h1, h2, ex = score(ev.net, ev.date)
        lines.append(f"S {r}: n={a[0]} net={a[1]:+.1f} gross={ev.gross.mean():+.1f} t={a[2]:+.2f} "
                     f"h={h1:+.1f}/{h2:+.1f} ex={ex[1]:+.1f} t={ex[2]:+.2f} ctl={cm:+.1f} (n={len(ct)})"
                     + (" PASS" if passes(a, h1, h2, ex, cm) else ""))
        for g, x in ev[ev.group.notna()].groupby("group"):
            a2 = score(x.net, x.date)[0]
            lines.append(f"  {r} [{g}] context: n={a2[0]} net={a2[1]:+.1f} t={a2[2]:+.2f}")
    return lines
