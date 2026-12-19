"""Pre-registered analysis of the intraday desk's profile / auction screen: C10 and C11 of
reports/scalp_options_bias_prereg_2026-12-19.md (head-of-desk edits 2026-12-19). Same pattern as
scalp_flow_stats / scalp_chain_stats: runs inside QC (qc/scalp_profile.py) and locally.

Inputs:
  trades: one row per level setup the algorithm simulated: date, sym, anchor ('prior' = prior
          session, 's5' = last 5 sessions, 'swing' = since the last 1-ATR daily pivot), setup
          ('val' long / 'vah' short), ret (bps, SIGNED by the setup's side: entry next bar open after the touch, target
          POC, stop 0.25 ATR beyond the level, stop first when one bar hits both, else the close),
          ctl (bps, signed: the same side from the 10:00 open to the close, the no-level control)
  days:   one row per (date, sym): oc (open -> close bps), pcd (whole-day put/call from the flow
          screen), open_side (+1 open above prior VAH, -1 below VAL, 0 inside), inside60 (minutes
          of 09:30-10:30 closing inside prior value), r60c (bps, raw: 10:30 open -> close)
Bias (C9c, fixed by head of desk as C10's bias input): the PRIOR session's pcd, terciles over the
sample; top = bullish (contrarian), bottom = bearish.
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

MIN_N = 30
MID = pd.Timestamp("2024-09-15")
CRASH = (pd.Timestamp("2025-03-01"), pd.Timestamp("2025-04-30"))
T_MIN = 2.0
REJECT_MIN, ACCEPT_MAX = 30, 15  # of the 60 minutes to 10:30 back inside value / still inside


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


def with_bias(days: pd.DataFrame) -> pd.DataFrame:
    d = days.sort_values(["sym", "date"]).copy()
    d["pcd_prev"] = d.groupby("sym").pcd.shift(1)
    q = d.pcd_prev.quantile([1 / 3, 2 / 3]).values
    d["bias"] = np.where(d.pcd_prev >= q[1], 1.0, np.where(d.pcd_prev <= q[0], -1.0, 0.0))
    d.loc[d.pcd_prev.isna(), "bias"] = 0.0
    return d


def rules(trades: pd.DataFrame, days: pd.DataFrame, costs: Dict[str, float]):
    """{name: (rows with side / ret / date / sym, control mean or None, extra bar or None)}."""
    d = with_bias(days)
    d["cost"] = d.sym.map(costs)
    t = trades.merge(d[["date", "sym", "bias"]], on=["date", "sym"], how="left")
    t["cost"] = t.sym.map(costs)
    t["side"] = np.where(t.setup == "val", 1.0, -1.0)
    agree = ((t.setup == "val") & (t.bias > 0)) | ((t.setup == "vah") & (t.bias < 0))
    out = {}
    lv = t[t.anchor == "prior"]
    ctl_lv = float((lv.ctl - lv.cost).mean()) if len(lv) else float("nan")
    out["C10a prior-session value levels only (touch -> POC)"] = (lv, ctl_lv, None)
    bias_days = d[d.bias != 0]
    bias_alone = float((bias_days.bias * bias_days.oc - bias_days.cost).mean())  # C9c alone
    for lab, anc in (("C10b prior-session levels + prior-day P/C bias (PRIMARY)", "prior"),
                     ("C10c 5-session levels + P/C bias", "s5"),
                     ("C10d swing-anchored levels + P/C bias", "swing")):
        x = t[(t.anchor == anc) & agree]
        lvl = t[t.anchor == anc]
        lvl_mean = float((lvl.ret - lvl.cost).mean()) if len(lvl) else float("nan")
        out[lab] = (x, max(lvl_mean, bias_alone), (lvl_mean, bias_alone))
    od = d[d.open_side != 0].copy()
    od["ret"] = od.r60c
    rej = od[od.inside60 >= REJECT_MIN].assign(side=lambda x: -x.open_side)
    acc = od[od.inside60 <= ACCEPT_MAX].assign(side=lambda x: x.open_side)
    out["C11a open outside value, rejected by 10:30 -> toward far edge, close"] = (
        rej, float((-od.open_side * od.ret - od.cost).mean()), None)
    out["C11b open outside value, accepted by 10:30 -> follow, close"] = (
        acc, float((od.open_side * od.ret - od.cost).mean()), None)
    return out


def analyze(trades: pd.DataFrame, days: pd.DataFrame, costs: Dict[str, float]) -> List[str]:
    lines = [f"days {len(days)} sessions {days.date.nunique()} trades {len(trades)}"]
    rs = rules(trades, days, costs)
    lines.append(f"step 1: trade counts (MIN_N = {MIN_N})")
    ok = {}
    for name, (sel, _, _) in rs.items():
        n = int(sel.ret.notna().sum())
        ok[name] = n >= MIN_N
        lines.append(f"N {name}: n={n}" + ("" if ok[name] else " UNDERPOWERED (dropped, not dead)"))
    lines.append("step 2: net bps, gate n>=30 t_day>=2 halves>0 ex-crash>0&t>=2 beats control")
    for name, (sel, cm, parts) in rs.items():
        if not ok[name]:
            continue
        s = sel.dropna(subset=["ret"])
        net = (s.ret if name.startswith("C10") else s.side * s.ret) - s.cost
        a, h1, h2, ex = score(net, s.date)
        extra = f" vs levels {parts[0]:+.1f} / bias {parts[1]:+.1f}" if parts else ""
        lines.append(f"S {name}: n={a[0]} net={a[1]:+.1f} t={a[2]:+.2f} h={h1:+.1f}/{h2:+.1f} "
                     f"ex={ex[1]:+.1f} t={ex[2]:+.2f} ctl={cm:+.1f}{extra}" + (" PASS" if passes(a, h1, h2, ex, cm) else ""))
    return lines
