"""Pre-registered analysis of the intraday desk's options-flow screen (C1 / C9 / C13 / C14 of
reports/scalp_options_bias_prereg_2026-12-19.md, head-of-desk edits 2026-12-19).

One definition, two callers: qc/scalp_flow.py runs it inside QuantConnect on the rows it holds in
memory (QC keeps only 100 KB of log per backtest and per day, too little for one row per session),
and reports/qc/scalp_flow_analysis.py runs it locally on logged rows. Pure pandas / numpy, no
research_desk imports, so run_qc can upload it beside main.py (run_qc.SHARED).

Rows: one per (date, sym) with pc60, pcd, s0, oc, tr90 and, per decision k in DECS, ag{k} mom{k}
r30_{k} r60_{k} eod{k} (returns in bps, raw). Costs: round trip bps per symbol (MICRO_COST_BPS).
Step 1 prints every rule's trade count and drops rules under MIN_N as underpowered BEFORE any
return is computed; step 2 scores the rest.
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

MIN_N = 30  # the desk's discovery floor; a rule below it is "underpowered", not "dead"
DECS = (30, 60, 90, 270, 330)
MID = pd.Timestamp("2024-09-15")  # halves split of the scalp discovery window
CRASH = (pd.Timestamp("2025-03-01"), pd.Timestamp("2025-04-30"))
T_MIN = 2.0


def _one(r, d):
    s = pd.DataFrame({"r": np.asarray(r, float), "d": np.asarray(d)}).dropna()
    if len(s) < 2:
        return len(s), float("nan"), float("nan")
    dm = s.groupby("d").r.mean()
    sd = dm.std(ddof=1)
    t = dm.mean() / (sd / np.sqrt(len(dm))) if len(dm) > 1 and sd > 0 else float("nan")
    return len(s), float(s.r.mean()), float(t)


def score(net, dates):
    d = pd.Series(pd.to_datetime(np.asarray(dates)))
    x = pd.Series(np.asarray(net, float))
    a = _one(x, d)
    h1 = _one(x[d < MID], d[d < MID])[1]
    h2 = _one(x[d >= MID], d[d >= MID])[1]
    e = (d < CRASH[0]) | (d > CRASH[1])
    ex = _one(x[e], d[e])
    return a, h1, h2, ex


def passes(a, h1, h2, ex, control):
    return (a[0] >= MIN_N and a[2] >= T_MIN and h1 > 0 and h2 > 0 and ex[1] > 0 and ex[2] >= T_MIN
            and a[1] > control)


def rules(df: pd.DataFrame, costs: Dict[str, float]):
    """{name: (selected rows with 'side', return column, control rows with 'side')}, plus the
    C14 pair as (rows with date/side/pr, pair cost) or None."""
    df = df.sort_values(["sym", "date"]).copy()
    df["cost"] = df.sym.map(costs)
    # C9: today's 10:30 P/C over the median of the prior 20 sessions' (>= 10 needed), per symbol
    df["pc60_med"] = df.groupby("sym").pc60.transform(lambda s: s.shift(1).rolling(20, min_periods=10).median())
    df["pc_ratio"] = df.pc60 / df.pc60_med
    df["pcd_prev"] = df.groupby("sym").pcd.shift(1)
    long = pd.concat([df.assign(k=k, ag=df[f"ag{k}"], mom=df[f"mom{k}"], r30=df[f"r30_{k}"],
                                r60=df[f"r60_{k}"], eod=df[f"eod{k}"]) for k in DECS], ignore_index=True)
    out = {}
    q1 = long.ag.quantile([.1, .9]).values
    t1 = long[(long.ag <= q1[0]) | (long.ag >= q1[1])].assign(side=lambda x: np.sign(x.ag))
    ctl = long.assign(side=np.sign(long.mom))  # control: follow the 30-min PRICE move, no flow
    out["C1a aggression tail -> follow, m30"] = (t1, "r30", ctl)
    out["C1b aggression tail -> follow, m60"] = (t1[t1.k != 330], "r60", ctl[ctl.k != 330])
    d60 = long[long.k == 60]
    q9 = d60.pc_ratio.quantile([1 / 3, 2 / 3]).values
    out["C9a P/C ratio top tercile -> long, m60"] = (d60[d60.pc_ratio >= q9[1]].assign(side=1.0), "r60", d60.assign(side=1.0))
    out["C9b P/C ratio bottom tercile -> short, m60"] = (d60[d60.pc_ratio <= q9[0]].assign(side=-1.0), "r60", d60.assign(side=-1.0))
    qd = df.pcd_prev.quantile([1 / 3, 2 / 3]).values
    c9c = df[(df.pcd_prev >= qd[1]) | (df.pcd_prev <= qd[0])].copy()
    c9c["side"] = np.where(c9c.pcd_prev >= qd[1], 1.0, -1.0)
    out["C9c prior-day P/C tercile (top long, bottom short), open->close"] = (c9c, "oc", df.assign(side=1.0))
    d90 = long[long.k == 90].assign(side=lambda x: np.sign(x.tr90))
    q13 = d90.s0.quantile(.9)
    out["C13 0DTE share top decile -> follow 11:00 trend, close"] = (d90[d90.s0 >= q13], "eod", d90)
    pair = None
    w = df.pivot(index="date", columns="sym", values=["pc60", "r60_60"]).dropna()
    if len(w) and {"SPY", "QQQ"} <= set(df.sym):
        diff = w["pc60"]["QQQ"] - w["pc60"]["SPY"]
        pr = w["r60_60"]["QQQ"] - w["r60_60"]["SPY"]
        qa = diff.quantile([.1, .9]).values
        sel = ((diff >= qa[1]) | (diff <= qa[0])).values
        side = np.where(diff.values >= qa[1], -1.0, 1.0)  # QQQ puts heavy vs SPY: short MNQ / long MES
        pair = (pd.DataFrame({"date": w.index[sel], "side": side[sel], "pr": pr.values[sel]}),
                costs["SPY"] + costs["QQQ"])
    return out, pair


C14 = "C14 QQQ-SPY P/C tail -> pair MNQ vs MES, m60"


def analyze(df: pd.DataFrame, costs: Dict[str, float]) -> List[str]:
    lines = [f"rows {len(df)} sessions {df.date.nunique()} {df.date.min():%Y-%m-%d}..{df.date.max():%Y-%m-%d}"]
    rs, pair = rules(df, costs)
    lines.append(f"step 1: trade counts (MIN_N = {MIN_N})")
    ok = {}
    for name, (sel, col, _) in rs.items():
        n = int(sel[col].notna().sum())
        ok[name] = n >= MIN_N
        lines.append(f"N {name}: n={n}" + ("" if ok[name] else " UNDERPOWERED (dropped, not dead)"))
    if pair is not None:
        ok[C14] = len(pair[0]) >= MIN_N
        lines.append(f"N {C14}: n={len(pair[0])}" + ("" if ok[C14] else " UNDERPOWERED (dropped, not dead)"))
    lines.append("step 2: net bps, gate n>=30 t_day>=2 halves>0 ex-crash>0&t>=2 beats control")
    for name, (sel, col, ctl) in rs.items():
        if not ok[name]:
            continue
        s = sel.dropna(subset=[col])
        a, h1, h2, ex = score(s.side * s[col] - s.cost, s.date)
        c = ctl.dropna(subset=[col])
        cm = float((c.side * c[col] - c.cost).mean())
        lines.append(f"S {name}: n={a[0]} net={a[1]:+.1f} t={a[2]:+.2f} h={h1:+.1f}/{h2:+.1f} "
                     f"ex={ex[1]:+.1f} t={ex[2]:+.2f} ctl={cm:+.1f}" + (" PASS" if passes(a, h1, h2, ex, cm) else ""))
    if pair is not None and ok.get(C14):
        p, cost = pair
        a, h1, h2, ex = score(p.side * p.pr - cost, p.date)
        lines.append(f"S {C14}: n={a[0]} net={a[1]:+.1f} t={a[2]:+.2f} h={h1:+.1f}/{h2:+.1f} "
                     f"ex={ex[1]:+.1f} t={ex[2]:+.2f} ctl=+0.0" + (" PASS" if passes(a, h1, h2, ex, 0.0) else ""))
    return lines
