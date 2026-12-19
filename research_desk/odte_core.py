"""Pure 0DTE trade arithmetic shared by the event desk's v2 QC algorithms: fills, credits, max
risk, strike choice and the cell statistics. Each function is a verbatim copy of the one in
qc/odte_spy.py (v1, run 2026-12-19), so v2 measures with the same code v1 did;
tests/test_odte_core.py fails if they drift. No QC, pandas or network imports, so a QC
algorithm can upload this file next to main.py (run_qc.SHARED)."""
from __future__ import annotations

import math
import statistics
from datetime import date

COMM = 0.65 / 100             # per share, per contract, per side
CRASH = (date(2025, 3, 1), date(2025, 4, 30))
H1_END = date(2024, 9, 30)


def px(bid, ask, side, f):
    """Fill price: side +1 buys at mid + f x spread, side -1 sells at mid - f x spread."""
    return (bid + ask) / 2 + side * f * (ask - bid)


def open_credit(legs, quotes, f):
    """legs: [(qty, right, strike)], qty < 0 short. quotes: {(right, strike): (bid, ask)}.
    Cash received to open (per share), before commission."""
    return sum(-q * px(*quotes[(r, k)], 1 if q > 0 else -1, f) for q, r, k in legs)


def close_cash(legs, quotes, f):
    """Cash received to close (negative = paid), per share, before commission."""
    return sum(q * px(*quotes[(r, k)], -1 if q > 0 else 1, f) for q, r, k in legs)


def mid_cost(legs, quotes):
    """Cost to close at mid (per share): what the stop and the target are compared with."""
    return -sum(q * (quotes[(r, k)][0] + quotes[(r, k)][1]) / 2 for q, r, k in legs)


def commission(legs):
    return sum(abs(q) for q, _, _ in legs) * COMM


def intrinsic(right, k, s):
    return max(s - k, 0.0) if right == "C" else max(k - s, 0.0)


def max_risk(legs, credit):
    """Largest loss at expiry (per share) for a position opened for `credit`; the payoff is
    piecewise linear, so checking every strike and both far ends is exact."""
    ks = sorted({k for _, _, k in legs})
    grid = [0.0] + ks + [ks[-1] + 1000.0]
    return -min(credit + sum(q * intrinsic(r, k, s) for q, r, k in legs) for s in grid)


def nearest(ks, target, spot):
    """Strike nearest target; a tie goes to the strike farther from spot (pre-registered)."""
    return min(ks, key=lambda k: (abs(k - target), -abs(k - spot)))


def cell(xs):
    """xs: [(date, return_on_risk, dollar_pnl_per_share, risk_per_share)] in date order.
    t is clustered by ISO week; drawdown is on the cumulative 1-lot dollar P&L."""
    if len(xs) < 3:
        return {"n": len(xs)}
    vals = [v for _, v, _, _ in xs]
    n, m = len(vals), sum(vals) / len(vals)
    wk = {}
    for d, v, _, _ in xs:
        key = d.isocalendar()[:2]
        wk[key] = wk.get(key, 0.0) + (v - m)
    g = len(wk)
    se = math.sqrt(sum(u * u for u in wk.values()) * g / (g - 1)) / n if g > 1 else float("nan")
    eq = peak = dd = 0.0
    for _, _, p, _ in xs:
        eq += 100 * p
        peak = max(peak, eq)
        dd = max(dd, peak - eq)
    exc = [v for d, v, _, _ in xs if not (CRASH[0] <= d <= CRASH[1])]
    h1 = [v for d, v, _, _ in xs if d <= H1_END]
    h2 = [v for d, v, _, _ in xs if d > H1_END]

    def avg(a):
        return sum(a) / len(a) if a else float("nan")
    return {"n": n, "weeks": g, "mean": m, "med": statistics.median(vals), "t": m / se if se else float("nan"),
            "hit": sum(1 for v in vals if v > 0) / n, "exc": avg(exc), "h1": avg(h1), "h2": avg(h2),
            "dd": dd, "dd_risk": dd / (100 * statistics.median(r for _, _, _, r in xs)),
            "pnl": 100 * sum(p for _, _, p, _ in xs), "vals": vals}


def welch_t(a, b):
    if a.get("n", 0) < 3 or b.get("n", 0) < 3:
        return float("nan")
    se = math.sqrt(statistics.pvariance(a["vals"]) / a["n"] + statistics.pvariance(b["vals"]) / b["n"])
    return (a["mean"] - b["mean"]) / se if se else float("nan")


def fmt(c):
    if c.get("n", 0) < 3:
        return f"n={c.get('n', 0)}"
    return (f"n={c['n']}/{c['weeks']}w mean={c['mean']*100:+.1f}% med={c['med']*100:+.1f}% t_wk={c['t']:.2f} "
            f"hit={c['hit']*100:.0f}% h1={c['h1']*100:+.1f}% h2={c['h2']*100:+.1f}% exc={c['exc']*100:+.1f}% "
            f"pnl=${c['pnl']:.0f} maxDD=${c['dd']:.0f} ({c['dd_risk']:.1f}x risk)")
