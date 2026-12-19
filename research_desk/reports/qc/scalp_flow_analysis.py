"""Local analysis of qc/scalp_flow*.py logs: candidates C1 / C9 / C13 / C14 of
reports/scalp_options_bias_prereg_2026-12-19.md (head-of-desk edits 2026-12-19).

Step 1 prints every rule's trade count and drops rules under MIN_N as "underpowered" BEFORE any
return is computed. Step 2 scores the rest: net of MICRO_COST_BPS per leg, date-clustered t,
halves (split 2024-09-15), ex-crash (2025-03-01..04-30 removed), and the no-bias control.

    python research_desk/reports/qc/scalp_flow_analysis.py research_desk/reports/qc/<run>.log.txt.gz (or .json) [...]
"""
import json, sys
import numpy as np, pandas as pd

sys.path.insert(0, ".")
from research_desk import config

MIN_N = 30
COST = config.MICRO_COST_BPS
MID, C0, C1 = pd.Timestamp("2024-09-15"), pd.Timestamp("2025-03-01"), pd.Timestamp("2025-04-30")
DECS = (30, 60, 90, 270, 330)


def parse(paths):
    rows = []
    for p in paths:
        if p.endswith(".gz"):
            import gzip
            lines = gzip.open(p, "rt").read().splitlines()
        else:
            lines = json.load(open(p)).get("logs", [])
        for line in lines:
            s = line if isinstance(line, str) else str(line)
            i = s.find("R|")
            if i < 0:
                continue
            f = s[i:].strip().split("|")
            r = {"date": pd.Timestamp(f[1]), "sym": f[2]}
            for kv in f[3:]:
                k, v = kv.split("=")
                if k.startswith("k") and k[1:].isdigit():
                    ag, mom, r30, r60, eod = (float(x) for x in v.split(","))
                    r.update({f"ag{k[1:]}": ag, f"mom{k[1:]}": mom, f"r30_{k[1:]}": r30,
                              f"r60_{k[1:]}": r60, f"eod{k[1:]}": eod})
                else:
                    r[k] = float(v)
            rows.append(r)
    return pd.DataFrame(rows).drop_duplicates(["date", "sym"]).sort_values(["sym", "date"])


def one(r, d):
    s = pd.DataFrame({"r": np.asarray(r, float), "d": np.asarray(d)}).dropna()
    if len(s) < 2:
        return len(s), np.nan, np.nan
    dm = s.groupby("d").r.mean()
    sd = dm.std(ddof=1)
    return len(s), s.r.mean(), (dm.mean() / (sd / np.sqrt(len(dm))) if len(dm) > 1 and sd > 0 else np.nan)


def score(net, d):
    d = pd.Series(np.asarray(d))
    net = pd.Series(np.asarray(net, float))
    a = one(net, d)
    h1, h2 = one(net[d < MID], d[d < MID])[1], one(net[d >= MID], d[d >= MID])[1]
    e = (d < C0) | (d > C1)
    ex = one(net[e], d[e])
    return a, h1, h2, ex


def main(paths):
    df = parse(paths)
    print(f"rows {len(df)} sessions {df.date.nunique()} {df.date.min():%Y-%m-%d}..{df.date.max():%Y-%m-%d}")
    df["cost"] = df.sym.map(COST)
    # C9 ratio: today's 10:30 P/C over the median of the prior 20 sessions' 10:30 P/C (>= 10 needed)
    df["pc60_med"] = df.groupby("sym").pc60.transform(lambda s: s.shift(1).rolling(20, min_periods=10).median())
    df["pc_ratio"] = df.pc60 / df.pc60_med
    df["pcd_prev"] = df.groupby("sym").pcd.shift(1)
    long = pd.concat([df.assign(k=k, ag=df[f"ag{k}"], mom=df[f"mom{k}"], r30=df[f"r30_{k}"],
                                r60=df[f"r60_{k}"]) for k in DECS], ignore_index=True)
    rules = {}
    # C1 minute-bar aggression, deciles over every (session, decision) row
    q1 = long.ag.quantile([.1, .9]).values
    t1 = long[(long.ag <= q1[0]) | (long.ag >= q1[1])].copy()
    t1["side"] = np.sign(t1.ag)
    ctl = long.assign(side=np.sign(long.mom))
    rules["C1a aggression tail -> follow, m30"] = (t1, "r30", ctl)
    rules["C1b aggression tail -> follow, m60"] = (t1[t1.k != 330], "r60", ctl[ctl.k != 330])
    # C9 P/C (contrarian), 10:30 entry, m60; terciles of the ratio
    d60 = long[long.k == 60]
    q9 = d60.pc_ratio.quantile([1 / 3, 2 / 3]).values
    rules["C9a P/C ratio top tercile -> long, m60"] = (d60[d60.pc_ratio >= q9[1]].assign(side=1.0), "r60", d60.assign(side=1.0))
    rules["C9b P/C ratio bottom tercile -> short, m60"] = (d60[d60.pc_ratio <= q9[0]].assign(side=-1.0), "r60", d60.assign(side=-1.0))
    qd = df.pcd_prev.quantile([1 / 3, 2 / 3]).values
    c9c = df[(df.pcd_prev >= qd[1]) | (df.pcd_prev <= qd[0])].assign(side=lambda x: np.where(x.pcd_prev >= qd[1], 1.0, -1.0))
    rules["C9c prior-day P/C tercile (top long, bottom short), open->close"] = (c9c, "oc", df.assign(side=1.0))
    # C13 0DTE share by 11:00, top decile -> follow the open->11:00 move to the close (entry 11:00)
    d90 = long[long.k == 90].assign(side=lambda x: np.sign(x.tr90), eod=lambda x: x.eod90)
    q13 = d90.s0.quantile(.9)
    rules["C13 0DTE share top decile -> follow 11:00 trend, close"] = (d90[d90.s0 >= q13], "eod", d90)
    # C14 QQQ - SPY 10:30 P/C, deciles over sessions; pair MNQ vs MES, m60
    w = df.pivot(index="date", columns="sym", values=["pc60", "r60_60"]).dropna()
    rules_pair = None
    if len(w):
        diff = w["pc60"]["QQQ"] - w["pc60"]["SPY"]
        pr = w["r60_60"]["QQQ"] - w["r60_60"]["SPY"]
        qa = diff.quantile([.1, .9]).values
        sel = (diff >= qa[1]) | (diff <= qa[0])
        side = np.where(diff >= qa[1], -1.0, 1.0)
        rules_pair = (pd.DataFrame({"date": w.index[sel], "side": side[sel.values], "pr": pr[sel].values}),
                      COST["SPY"] + COST["QQQ"])
    # step 1: power check, before any return
    print("\n-- step 1: trade counts (MIN_N = 30)")
    ok = {}
    for name, (sel, col, _) in rules.items():
        n = int(sel[col].notna().sum())
        ok[name] = n >= MIN_N
        print(f"{name:62s} n={n:5d} {'' if ok[name] else 'UNDERPOWERED (dropped, not dead)'}")
    if rules_pair is not None:
        n = len(rules_pair[0])
        ok["C14"] = n >= MIN_N
        print(f"{'C14 QQQ-SPY P/C tail -> pair MNQ vs MES, m60':62s} n={n:5d} {'' if ok['C14'] else 'UNDERPOWERED (dropped, not dead)'}")
    # step 2: returns for the powered rules
    print("\n-- step 2: net bps at micro cost; gate n>=30, t_day>=2, halves>0, ex-crash>0 & t>=2, beats control")
    for name, (sel, col, ctl) in rules.items():
        if not ok[name]:
            continue
        s = sel.dropna(subset=[col])
        net = s.side * s[col] - s.cost
        a, h1, h2, ex = score(net, s.date)
        c = ctl.dropna(subset=[col])
        cm = (c.side * c[col] - c.cost).mean()
        pas = a[0] >= MIN_N and a[2] >= 2 and h1 > 0 and h2 > 0 and ex[1] > 0 and ex[2] >= 2 and a[1] > cm
        print(f"{name:62s} n={a[0]:5d} net={a[1]:+7.1f} t_day={a[2]:+5.2f} | halves {h1:+6.1f}/{h2:+6.1f} | "
              f"ex-crash {ex[1]:+6.1f} t{ex[2]:+5.2f} | control {cm:+6.1f} {'PASS' if pas else ''}")
    if rules_pair is not None and ok.get("C14"):
        p, cost = rules_pair
        net = p.side * p.pr - cost
        a, h1, h2, ex = score(net, p.date)
        pas = a[0] >= MIN_N and a[2] >= 2 and h1 > 0 and h2 > 0 and ex[1] > 0 and ex[2] >= 2 and a[1] > 0
        print(f"{'C14 QQQ-SPY P/C tail -> pair MNQ vs MES, m60':62s} n={a[0]:5d} net={a[1]:+7.1f} t_day={a[2]:+5.2f} | "
              f"halves {h1:+6.1f}/{h2:+6.1f} | ex-crash {ex[1]:+6.1f} t{ex[2]:+5.2f} | control  +0.0 (no-bias pair) {'PASS' if pas else ''}")


if __name__ == "__main__":
    main(sys.argv[1:])
