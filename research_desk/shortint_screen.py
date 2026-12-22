"""FINRA short-interest screen (event desk), pre-registered at 0fed0bb
(reports/strategy_drafts/EV-shortint-preregistration.md), GO from the head of desk 2026-12-22.

Universe: the tight set (prior close >= $20, ADV20 >= $50M) on the entry session, with a FINRA row.
Entry: the close of the first session after the loader's stamp (settlement + 8 federal business days,
23:00 ET; FINRA publishes at + 7). Hold: 10 sessions, xout_dclose_d10. Return: excess over that
period's equal-weight universe, signed by side, minus 10 bps.
  P1  top-decile days-to-cover, short         (primary, t >= 2)
  T1  top-decile SI change %, short           (tweak; t >= 3 if P1 fails)
  T2  top-decile days-to-cover with pre_ret20 > 0, long (squeeze tweak; t >= 3 if P1 fails)
t is clustered by period: one equal-weight portfolio return per period.
"""
from __future__ import annotations

from datetime import date
from typing import Dict

import numpy as np
import pandas as pd

COST = 10 / 1e4
DECILE = 0.10
H1_END = pd.Timestamp("2024-09-30")
CRASH = (pd.Timestamp("2025-03-01"), pd.Timestamp("2025-04-30"))
RULES = {"P1": ("ev_dtc", -1, None), "T1": ("ev_si_chg_pct", -1, None), "T2": ("ev_dtc", 1, "pre_ret20")}


def period_t(x: pd.Series) -> float:
    x = x.dropna()
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 1 and x.std(ddof=1) > 0 else float("nan")


def _pick(g: pd.DataFrame, col: str, cond: str) -> pd.DataFrame:
    g = g.dropna(subset=[col])
    k = int(np.ceil(DECILE * len(g)))
    top = g.nlargest(k, col)
    return top[top[cond] > 0] if cond else top


def cell(panel: pd.DataFrame, rule: str) -> Dict:
    col, side, cond = RULES[rule]
    per, n = [], 0
    for d, g in panel.dropna(subset=["xout_dclose_d10"]).groupby("entry"):
        univ = g["xout_dclose_d10"].mean()
        top = _pick(g, col, cond)
        if top.empty:
            continue
        r = side * (top["xout_dclose_d10"] - univ) - COST
        per.append((d, r.mean()))
        n += len(top)
    s = pd.Series(dict(per)).sort_index()
    if s.empty:
        return {"n": 0, "periods": 0}
    ex = s[(s.index < CRASH[0]) | (s.index > CRASH[1])]
    return {"n": n, "periods": len(s), "mean": float(s.mean()), "t": period_t(s), "hit": float((s > 0).mean()),
            "h1": float(s[s.index <= H1_END].mean()), "h2": float(s[s.index > H1_END].mean()),
            "exc": float(ex.mean()), "t_exc": period_t(ex)}
