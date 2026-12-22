"""COT-P: CFTC Commitments of Traders positioning extremes, contrarian (swing desk). Pre-registered with the head
of desk, approved 2026-12-22 07:04 UTC at 0dc9fcc with edits; this header and bar committed BEFORE any run.
Data: research_desk/catalysts/cot.csv (cot.py; TFF leveraged funds for ES/NQ/RTY/ZN, disaggregated managed money
for GC/CL; Tuesday positions usable from the open of the first session after the Friday release, one business
day later per federal holiday in the release week).
PUBLISHED (COT-P): COT Index = Williams min-max of net speculator position over the trailing 156 weeks (this week
  included). Index > 90 -> SHORT the market, < 10 -> LONG (contrarian), one trade per market-week.
  Entry at the open on the report's usable date; exit at the close 5 sessions later (the tree's dopen -> d5).
TWEAK T1 (the only one approved; judged only if COT-P fails, then needs t >= 3): cot_chg (weekly change of net
  speculator position / open interest) at or above the 90th percentile of its own trailing 156 weeks -> SHORT, at or
  below the 10th -> LONG. Same entry and hold. (T2, "with the speculators", was NOT approved: it is the sign
  flip of COT-P.)
Underlying for discovery: the desk's proxy table (daily_proxy_discovery.csv.gz) ETF returns as stand-ins: ES->SPY,
  NQ->QQQ, RTY->IWM, ZN->TLT, GC->GLD, CL->USO. 6E is DROPPED (no local proxy): discovery runs on 82 extreme
  weeks (power count 91 incl. 6E's 9). ZN->TLT is a DURATION MISMATCH (10y note vs 20y+ ETF): reported next to
  the result; if ZN drives a pass, it is re-priced with ZN futures on QC before any claim.
Costs, round trip in bps of notional, micro contracts (config.MICRO_COST_BPS / FUTURES_EVENT_COST_BPS): ES 0.9
  (MES), NQ 0.5 (MNQ), RTY 1.6 (M2K), GC 0.9 (MGC), CL 3.2 (MCL), ZN 1.7 (no micro listed).
Window: discovery only, entries 2024-01-01..2025-06-30 (by usable date). Validation is dispatched by the head of
  desk via CI. Halves: entries ..2024-09-30 / 2024-10-01..
BAR (pre-registered, per rule): pooled n >= 30; mean net > 0; t >= 2 clustered by entry week; both halves > 0;
  NOT one-market-concentrated: dropping any single market leaves the pooled mean > 0, AND no market supplies
  more than 50% of the summed net P&L (judged only when the sum is positive). Per-market n and mean reported
  either way.
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/2026-12-22-cot_precheck.py
RESULT (first run, 2026-12-22, after 2c08cfa committed this header): COT-P FAIL: n=82, -36.4 bps, t_wk -1.43,
halves -26.0/-60.1; longs -22.9 (41), shorts -49.9 (41); GC -62.1 x 37 (77% of the loss), ZN -29.0 x 26 (via TLT).
T1 FAIL: n=110, +18.9 bps, t_wk 0.52 (needs 3); CL alone 100% of the sum, RTY -42.6, ES -38.1. Closed, no variants."""
import numpy as np, pandas as pd

from research_desk import config, cot

MAP = {"ES": "SPY", "NQ": "QQQ", "RTY": "IWM", "ZN": "TLT", "GC": "GLD", "CL": "USO"}
COST = {"ES": config.MICRO_COST_BPS["SPY"], "NQ": config.MICRO_COST_BPS["QQQ"], "RTY": config.MICRO_COST_BPS["IWM"],
        "GC": config.FUTURES_EVENT_COST_BPS["MGC"], "CL": config.FUTURES_EVENT_COST_BPS["MCL"],
        "ZN": config.FUTURES_EVENT_COST_BPS["ZN"]}
LO, HI = pd.Timestamp("2024-01-01"), pd.Timestamp("2025-06-30")
H1_END = pd.Timestamp("2024-09-30")

rep = pd.read_csv("research_desk/catalysts/cot.csv", parse_dates=["report", "usable"])
rep = rep[rep["market"].isin(MAP)].sort_values(["market", "report"]).copy()
rep["chg_q"] = rep.groupby("market")["cot_chg"].transform(
    lambda s: s.rolling(156, min_periods=156).apply(lambda w: (w[:-1] < w[-1]).mean() if len(w) > 1 else np.nan, raw=True))
px = pd.read_csv("research_desk/data/daily_proxy_discovery.csv.gz", usecols=["symbol", "date", "out_dopen_d5"],
                 parse_dates=["date"])


def trades(rule):
    out = []
    for r in rep.itertuples():
        if not (LO <= r.usable <= HI):
            continue
        if rule == "COT-P":
            side = -1 if r.cot_idx > 90 else (1 if r.cot_idx < 10 else 0)
        else:
            side = -1 if r.chg_q >= 0.9 else (1 if r.chg_q <= 0.1 else 0)
        if side == 0 or (r.cot_idx != r.cot_idx and rule == "COT-P"):
            continue
        row = px[(px["symbol"] == MAP[r.market]) & (px["date"] == r.usable)]
        if row.empty or pd.isna(row["out_dopen_d5"].iloc[0]):
            out.append(dict(market=r.market, d=r.usable, side=side, ret=np.nan))
            continue
        out.append(dict(market=r.market, d=r.usable, side=side,
                        ret=side * row["out_dopen_d5"].iloc[0] - COST[r.market] / 1e4))
    return pd.DataFrame(out)


def t_week(x, d):
    e = pd.Series((x - x.mean()).to_numpy(), index=d.dt.to_period("W").to_numpy()).groupby(level=0).sum()
    return x.mean() / (np.sqrt((e ** 2).sum()) / len(x)) if len(e) > 1 else float("nan")


for rule in ("COT-P", "T1"):
    T = trades(rule)
    miss = int(T["ret"].isna().sum()) if len(T) else 0
    T = T.dropna(subset=["ret"])
    if T.empty:
        print(f"{rule}: no trades"); continue
    x = T["ret"]
    n, m, t = len(T), x.mean(), t_week(x, T["d"])
    h1, h2 = x[T["d"] <= H1_END].mean(), x[T["d"] > H1_END].mean()
    per = T.groupby("market")["ret"].agg(["count", "mean", "sum"])
    drop_ok = all(T.loc[T["market"] != mk, "ret"].mean() > 0 for mk in per.index)
    tot = x.sum()
    cap_ok = bool(tot > 0 and (per["sum"] / tot).max() <= 0.5)
    ok = n >= 30 and m > 0 and t >= 2 and h1 > 0 and h2 > 0 and drop_ok and cap_ok
    need = "" if rule == "COT-P" else " (tweak: counts only if COT-P fails, and needs t >= 3)"
    print(f"{rule}: n={n} (no proxy row: {miss}) mean={m * 1e4:+.1f} bps t_wk={t:.2f} halves {h1 * 1e4:+.1f}/{h2 * 1e4:+.1f} "
          f"drop-one {'ok' if drop_ok else 'FAILS'} 50%-cap {'ok' if cap_ok else 'FAILS'} -> {'PASS' if ok else 'FAIL'}{need}")
    print(f"  longs n={int((T.side > 0).sum())} mean={T.loc[T.side > 0, 'ret'].mean() * 1e4:+.1f} | "
          f"shorts n={int((T.side < 0).sum())} mean={T.loc[T.side < 0, 'ret'].mean() * 1e4:+.1f} bps")
    for mk, r in per.iterrows():
        share = r["sum"] / tot if tot else float("nan")
        flag = "  <- ZN via TLT: duration mismatch" if mk == "ZN" else ""
        print(f"  {mk}: n={int(r['count'])} mean={r['mean'] * 1e4:+.1f} bps share of sum={share:+.0%}{flag}")
