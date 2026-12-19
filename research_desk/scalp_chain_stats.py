"""Pre-registered analysis of the intraday desk's chain-state screen: C2-C8 of
reports/scalp_options_bias_prereg_2026-12-19.md (head-of-desk edits 2026-12-19). C12 (post-opex
sessions, ~18 in discovery) was dropped before any run as underpowered.

Same pattern as scalp_flow_stats: one definition run inside QuantConnect (qc/scalp_chain.py) on
rows held in memory, and locally on any saved rows. Pure pandas / numpy; uploaded by run_qc.

Row per (date, sym): gex (net GEX at the prior close, market_levels sign convention), flip,
mx (max-OI strike of that day's expiry), im150 (0DTE straddle / spot at 12:00), sk15 / sk60 /
sk210 (25-delta put IV - call IV at 09:45 / 10:30 / 13:00), vix and vix9 (prior close), hi12 /
lo12 (09:30-12:00 range), dh / dl / last (day high, low, last close), and o{k} / c{k}: the open /
close of minute bar k (minutes after 09:30) for the bars the rules use.
gflag = 1 marks a session whose GEX snapshot failed the agreed data-quality check (median
|market_levels.bs_gamma / QC gamma - 1| > 2% over 20 near-ATM contracts within 7 days; head of desk
2026-12-19, 0DTE pre-registration item 6): such rows are left out of every GEX-conditioned rule
(C2-C5), selection and control alike, and counted on their own line.
Step 1 prints trade counts and drops rules under MIN_N before any return; step 2 scores the rest.
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd

MIN_N = 30
MID = pd.Timestamp("2024-09-15")
CRASH = (pd.Timestamp("2025-03-01"), pd.Timestamp("2025-04-30"))
T_MIN = 2.0
DECS = (30, 60, 90, 270, 330)
ATR_DAYS = 14   # the desk's usual ATR length, on prior sessions' high-low ranges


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


def _ret(x, a, b):
    """bps from price column a to price column b."""
    return (x[b] / x[a] - 1) * 1e4


def rules(df: pd.DataFrame, costs: Dict[str, float]):
    """{name: (selected rows with side and ret, control rows with side and ret)}."""
    df = df.sort_values(["sym", "date"]).copy()
    df["cost"] = df.sym.map(costs)
    rng = (df.dh - df.dl) / df["last"]
    df["atr_pct"] = rng.groupby(df.sym).transform(lambda s: s.shift(1).rolling(ATR_DAYS, min_periods=5).mean())
    out = {}
    # 30-minute move into each decision: c[k-1] / c[k-31] (10:00: / the open)
    long = []
    for k in DECS:
        ref = df[f"c{k - 31}"] if k >= 31 else df["o0"]
        h = k + 30
        long.append(df.assign(k=k, mom=(df[f"c{k - 1}"] / ref - 1) * 1e4, r30=_ret(df, f"o{k}", f"o{h}")))
    long = pd.concat(long, ignore_index=True)
    p70 = long.mom.abs().quantile(.7)
    big = long[long.mom.abs() >= p70]
    fade = big.assign(side=-np.sign(big.mom), ret=big.r30)
    follow = big.assign(side=np.sign(big.mom), ret=big.r30)
    good = lambda x: x[x.gflag != 1] if "gflag" in x else x  # GEX snapshot passed the gamma check
    fade, follow = good(fade), good(follow)
    out["C2a GEX>0: fade a 30-min move >= p70, m30"] = (fade[fade.gex > 0], fade)
    out["C2b GEX<0: follow a 30-min move >= p70, m30"] = (follow[follow.gex < 0], follow)
    d60 = long[long.k == 60]
    d60 = d60[d60.mom.abs() >= d60.mom.abs().quantile(.7)].assign(
        side=lambda x: np.sign(x.mom), ret=lambda x: _ret(x, "o60", "o120"))
    d60 = good(d60)
    out["C3 below gamma flip at 10:30, strong 30-min move -> follow, m60"] = (d60[d60.c59 < d60.flip], d60)
    pin = good(df.assign(side=np.sign(df.mx - df.c329), ret=_ret(df, "o330", "last")).dropna(subset=["mx"]))
    near = (pin.mx - pin.c329).abs() <= 0.5 * pin.atr_pct * pin.c329
    out["C4 max-OI strike within 0.5 ATR at 15:00 -> toward it, close"] = (pin[near], pin)
    c5 = good(df.assign(side=1.0, ret=_ret(df, "o330", "last")))
    out["C5 GEX>0 -> long 15:00-close"] = (c5[c5.gex > 0], c5)
    r6 = df.assign(ratio=df.im150 / ((df.hi12 - df.lo12) / df.o0), mv=np.sign(df.c149 / df.o0 - 1),
                   ret=_ret(df, "o150", "last")).dropna(subset=["ratio"])
    q6 = r6.ratio.quantile([1 / 3, 2 / 3]).values
    out["C6a implied/realized top tercile at 12:00 -> follow, close"] = (
        r6[r6.ratio >= q6[1]].assign(side=lambda x: x.mv), r6.assign(side=r6.mv))
    out["C6b implied/realized bottom tercile at 12:00 -> fade, close"] = (
        r6[r6.ratio <= q6[0]].assign(side=lambda x: -x.mv), r6.assign(side=-r6.mv))
    for lab, k, e, x in (("C7a skew change 09:45->10:30 tails, m60", "sk60", "o60", "o120"),
                         ("C7b skew change 09:45->13:00 tails, m60", "sk210", "o210", "o270")):
        s = df.assign(dsk=df[k] - df.sk15, ret=_ret(df, e, x)).dropna(subset=["dsk"])
        q = s.dsk.quantile([.1, .9]).values
        t = s[(s.dsk >= q[1]) | (s.dsk <= q[0])].copy()
        t["side"] = np.where(t.dsk >= q[1], -1.0, 1.0)  # steepening put skew -> short
        out[lab] = (t, None)
    r8 = df.assign(vr=df.vix9 / df.vix, mv=np.sign(df.c59 / df.o0 - 1), ret=_ret(df, "o60", "last")).dropna(subset=["vr"])
    out["C8a VIX9D/VIX > 1 (prior close) -> follow 10:30 move, close"] = (
        r8[r8.vr > 1].assign(side=lambda x: x.mv), r8.assign(side=r8.mv))
    out["C8b VIX9D/VIX < 0.9 -> fade 10:30 move, close"] = (
        r8[r8.vr < 0.9].assign(side=lambda x: -x.mv), r8.assign(side=-r8.mv))
    return out


def analyze(df: pd.DataFrame, costs: Dict[str, float]) -> List[str]:
    lines = [f"rows {len(df)} sessions {df.date.nunique()} {df.date.min():%Y-%m-%d}..{df.date.max():%Y-%m-%d}",
             "C12 post-opex: dropped before the run, ~18 sessions (UNDERPOWERED, not dead)"]
    nflag = int(df.loc[df.gflag == 1, "date"].nunique()) if "gflag" in df else 0
    lines.append(f"GEX data-quality flag: {nflag} sessions left out of C2-C5 (gamma check > 2%)")
    rs = rules(df, costs)
    lines.append(f"step 1: trade counts (MIN_N = {MIN_N})")
    ok = {}
    for name, (sel, _) in rs.items():
        n = int((sel.ret.notna() & sel.side.notna() & (sel.side != 0)).sum())
        ok[name] = n >= MIN_N
        lines.append(f"N {name}: n={n}" + ("" if ok[name] else " UNDERPOWERED (dropped, not dead)"))
    lines.append("step 2: net bps, gate n>=30 t_day>=2 halves>0 ex-crash>0&t>=2 beats control")
    for name, (sel, ctl) in rs.items():
        if not ok[name]:
            continue
        s = sel.dropna(subset=["ret", "side"])
        s = s[s.side != 0]
        a, h1, h2, ex = score(s.side * s.ret - s.cost, s.date)
        if ctl is None:
            cm = 0.0
        else:
            c = ctl.dropna(subset=["ret", "side"])
            c = c[c.side != 0]
            cm = float((c.side * c.ret - c.cost).mean())
        lines.append(f"S {name}: n={a[0]} net={a[1]:+.1f} t={a[2]:+.2f} h={h1:+.1f}/{h2:+.1f} "
                     f"ex={ex[1]:+.1f} t={ex[2]:+.2f} ctl={cm:+.1f}" + (" PASS" if passes(a, h1, h2, ex, cm) else ""))
    return lines
