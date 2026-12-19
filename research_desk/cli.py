"""python -m research_desk.cli <command>

  seed                      add the root ideas (once; existing ids are left alone)
  add --id ... --filter ... --side ... --decision ... --hold ... --rationale ... [--parent ...]
  build [--max-events N]    fetch data, build features (needs Alpaca credentials)
  evaluate --window discovery|validation|holdout [--full]
                            discovery uses the committed table unless --full;
                            validation / holdout need --full (CI cache only)
  watchlist                 write reports/watchlist/<last session>.md (needs --full table)
  review <id> --approve [--note ...] | --park REASON
                            head-of-desk risk review; validation runs only on approved nodes
  report                    write reports/tree.md
  split <id> [--top 15]     cut a node's events by every known feature, best slices first
  untagged [--n 40]         discovery gaps without a web catalyst tag, largest gaps first
                            [--stage bias] [--gap-dir up|down] [--sample N --seed S] random draw
  probe-options             check whether this Alpaca account serves historical option bars
  inspect-open [--file F] [--minutes N]
                            print the first regular minutes of SYMBOL,DATE lines (CI cache)
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from research_desk import config, tree as T

# Root ideas. Each is a question, not a belief: the tree prunes what the data rejects.
SEEDS = [
    dict(id="R0", filter="True", side="with_gap", decision="open", hold="eod",
         rationale="Baseline: do 3%+ gaps continue intraday on average? Every other open/eod node is judged against this."),
    dict(id="R1", filter="True", side="with_gap", decision="close", hold="d2",
         rationale="Baseline swing: after a catalyst day, does the move continue for two more sessions?"),
    dict(id="R2", filter="news_cat == 'earnings'", side="with_gap", decision="open", hold="eod",
         rationale="Earnings gaps carry new fundamental information; continuation should beat no-news gaps."),
    dict(id="R3", filter="news_cat == 'earnings'", side="with_gap", decision="close", hold="d5",
         rationale="Post-earnings drift (the PEAD desk found a filtered edge; this is the unfiltered root)."),
    dict(id="R4", filter="news_cat == 'none'", side="against_gap", decision="open", hold="eod",
         rationale="Gaps with no identifiable news are often order-flow noise and tend to fill."),
    dict(id="R5", filter="news_cat == 'analyst'", side="with_gap", decision="or15", hold="eod",
         rationale="Analyst-driven gaps are weaker information; only those that hold the first 15 minutes may continue."),
    dict(id="R6", filter="gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0", side="long", decision="close", hold="d2",
         rationale="Catalyst in the direction of an existing daily uptrend: trend + catalyst confluence (the setup Noah described)."),
    dict(id="R7", filter="gap_pct >= 0.02 and pre_open_above_vah == 1", side="long", decision="or15", hold="eod",
         rationale="Opening above the prior day's value area means price accepted a new level; acceptance should continue."),
    # ---- Pullback roots (2026-12-10): one per entry level, both gap directions, scalp with a stop.
    # Gap up -> long (calls) at support; gap down -> short (puts) at resistance.
    *[dict(id=f"PB-{lv}", filter="True", side="with_gap", decision=f"pb_{lv}", hold="eods",
           rationale=why) for lv, why in [
        ("vwap", "Gap participants who missed the open buy (sell) the first return to the session's average price."),
        ("ema9_5m", "In a trending gap day, intraday momentum traders defend the short 5-minute average."),
        ("or15", "The opening-range extreme is where the first wave of gap demand (supply) appeared; a retest that holds confirms it."),
        ("gap50", "A half-filled gap that holds shows the overnight repricing was accepted, not faded."),
        ("prev_ext", "Yesterday's high (low) was resistance (support); after the gap it should flip and hold."),
        ("pm_ext", "The premarket high (low) is the first level gap traders watch; a retest after the open is a known re-entry."),
        ("poc", "Yesterday's highest-volume price is where most holders' cost sits; they defend it."),
        ("va_edge", "Price that left yesterday's value area returns to its edge and is rejected if the new value is accepted."),
        ("delta_prev", "The price where buyers (sellers) were most one-sided before the gap marks resting interest that should defend it."),
        ("delta_or15", "The price where the opening drive's buyers (sellers) were most aggressive is where they add on a retest."),
    ]],
    # ---- Direction roots: failed gaps (puts on a failing gap up, calls on a failing gap down)
    dict(id="F1", filter="or15_ret_with_gap < 0", side="against_gap", decision="or15", hold="eod",
         rationale="A gap that loses ground in the first 15 minutes shows the catalyst was already priced; trapped gap buyers (sellers) exit through the day."),
    # ---- Swing root on the daily: gap held into the close
    dict(id="S1", filter="day_gap_held == 1 and day_close_pos > 0.7", side="with_gap", decision="close", hold="d2",
         rationale="A gap that held and closed near the day's extreme was accepted by the whole session; follow-through over the next days is the swing."),
]


def _table(full: bool, stage: str = "entry") -> pd.DataFrame:
    from research_desk.build import load_table
    return load_table(full, stage)


STAGES = ("entry", "bias", "scalp", "proxy", "penny", "levels", "events", "every")


def _tree_path(stage: str):
    # read at call time so tests can redirect the files
    return {"bias": config.BIAS_TREE_FILE, "scalp": config.SCALP_TREE_FILE,
            "proxy": config.PROXY_TREE_FILE, "penny": config.PENNY_TREE_FILE,
            "levels": config.LEVELS_TREE_FILE, "events": config.EVENTS_TREE_FILE,
            "every": config.EVERY_TREE_FILE}.get(stage, config.TREE_FILE)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="research_desk")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sd = sub.add_parser("seed")
    a = sub.add_parser("add")
    for k in ("id", "filter", "side", "decision", "hold", "rationale"):
        a.add_argument(f"--{k}", required=True)
    a.add_argument("--parent")
    b = sub.add_parser("build")
    b.add_argument("--max-events", type=int, default=config.MAX_EVENTS_PER_RUN)
    e = sub.add_parser("evaluate")
    e.add_argument("--window", choices=list(config.WINDOWS), required=True)
    e.add_argument("--full", action="store_true")
    sub.add_parser("watchlist")
    rp = sub.add_parser("report")
    sub.add_parser("probe-options")
    io = sub.add_parser("inspect-open")
    io.add_argument("--file", default=str(Path(__file__).resolve().parent / "inspect_open.txt"))
    io.add_argument("--minutes", type=int, default=10)  # 10: the bad-print cases settle within minutes
    sp = sub.add_parser("split")
    sp.add_argument("id")
    sp.add_argument("--top", type=int, default=15)
    rv = sub.add_parser("review")  # head-of-desk risk review (DESK.md) before validation
    rv.add_argument("id")
    g = rv.add_mutually_exclusive_group(required=True)
    g.add_argument("--approve", action="store_true")
    g.add_argument("--park", metavar="REASON")
    rv.add_argument("--note", default="")
    # --stage bias: the daily-bar bias tree (bias.py); entry (default): the minute-level tree
    for p in (sd, a, e, rp, sp, rv):
        p.add_argument("--stage", choices=STAGES, default="entry")
    fw = sub.add_parser("forward")  # RSI(2) futures paper forward test (research_desk/forward.py)
    fw.add_argument("--alert-file", default="")  # written only when something is entered or exited
    u = sub.add_parser("untagged")
    u.add_argument("--n", type=int, default=40)
    u.add_argument("--min-gap", type=float, default=0.0)  # e.g. 0.05: only |gap| >= 5%
    u.add_argument("--per-month", type=int, default=0)  # cap per calendar month; listed by month
    u.add_argument("--stage", choices=STAGES, default="entry")  # bias: draw from the daily table
    u.add_argument("--gap-dir", choices=("up", "down", "both"), default="both")
    # --sample N: N drawn at random (seeded) instead of the largest gaps, so tags look like
    # the node's events rather than its biggest ones
    u.add_argument("--sample", type=int, default=0)
    u.add_argument("--seed", type=int, default=0)
    args = ap.parse_args(argv)

    if args.cmd == "seed":
        from research_desk import bias
        path = _tree_path(args.stage)
        from research_desk import catalyst_stage, everyday, levels, penny, proxy, scalp
        seeds = {"bias": bias.seeds, "scalp": scalp.seeds, "proxy": proxy.seeds, "penny": penny.seeds,
                 "levels": levels.seeds, "events": catalyst_stage.seeds, "every": everyday.seeds}.get(args.stage, lambda: SEEDS)()
        tree = T.load(path)
        have = {n["id"] for n in tree["nodes"]}
        added = [s["id"] for s in seeds if s["id"] not in have]
        for s in seeds:
            if s["id"] in added:
                T.add_node(tree, origin="seed", **s)
        T.save(tree, path)
        print(f"seed ({args.stage}): added {len(added)} {added}, kept {len(seeds) - len(added)}")
    elif args.cmd == "add":
        path = _tree_path(args.stage)
        tree = T.load(path)
        n = T.add_node(tree, id=args.id, filter=args.filter, side=args.side, decision=args.decision,
                       hold=args.hold, rationale=args.rationale, parent=args.parent)
        df = _table(False, args.stage)
        if not df.empty:
            T.validate_spec(n, df.columns)  # refuse look-ahead columns before saving
        T.save(tree, path)
        print(f"added {n['id']}")
    elif args.cmd == "review":
        path = _tree_path(args.stage)
        tree = T.load(path)
        if args.approve:
            T.approve(tree, args.id, note=args.note)
        else:
            T.park(tree, args.id, reason=args.park)
        T.save(tree, path)
        print(f"{args.id}: {'approved' if args.approve else 'parked'}")
    elif args.cmd == "build":
        from research_desk import build
        print(json.dumps(build.run(args.max_events), indent=1, default=str))
    elif args.cmd == "evaluate":
        if args.window != "discovery" and not args.full:
            print("validation / holdout need --full (the CI cache); refusing", file=sys.stderr)
            return 2
        df = _table(args.full, args.stage)
        if df.empty or "date" not in df.columns:
            print(f"no feature table ({args.stage}) to evaluate (did the build finish?); refusing", file=sys.stderr)
            return 2
        path = _tree_path(args.stage)
        tree = T.load(path)
        counts = T.evaluate(tree, df, args.window)
        T.save(tree, path)
        print(json.dumps({"stage": args.stage, "window": args.window, **counts}))
    elif args.cmd == "watchlist":
        from research_desk import build, watchlist
        from research_desk.alpaca import NY
        df = _table(True)
        if df.empty:
            print("no feature table yet", file=sys.stderr)
            return 1
        home = config.rd_home()
        # The last trading session in the daily cache, not the last day that had an event.
        session = pd.read_csv(home / build.DAILY_FILE, usecols=["date"], parse_dates=["date"])["date"].max().date()
        p = home / build.NEWS_DIR / f"{session:%Y-%m}.json.gz"  # written by build
        rows = json.load(gzip.open(p, "rt"))["rows"] if p.exists() else []
        recs = [{"symbol": s, "t": r["t"], "headline": r["headline"]} for r in rows for s in r.get("symbols", [])]
        nd = pd.DataFrame(recs, columns=["symbol", "t", "headline"])
        if not nd.empty:
            nd["t"] = pd.to_datetime(nd["t"], utc=True).dt.tz_convert(NY)
        print(watchlist.write(T.load(), df, nd, session))
    elif args.cmd == "split":
        df = _table(False, args.stage)
        path = _tree_path(args.stage)
        tree = T.load(path)
        rows = T.split(tree, df, args.id)
        T.save(tree, path)  # records the scan count
        print(f"{args.id}: {len(rows)} slices scanned (total scans {tree['scans']})")
        for r in rows[:args.top]:
            print(f"t={r['t']:>5} t_day={r.get('t_day', '-')!s:>5}/{r.get('days', '-')}d n={r['n']:>4} mean={r['mean_bps']:>6}bps hit={r['hit']} "
                  f"halves={r['half1_bps']}/{r['half2_bps']} ex-crash={r['ex_crash_bps']}bps"
                  f" t_day={r['ex_crash_t_day']} n={r['ex_crash_n']} :: {r['filter']}")
    elif args.cmd == "untagged":
        df = _table(False, args.stage)
        if df.empty:
            print("no discovery table yet", file=sys.stderr)
            return 1
        x = df[df["web_cat"] == "unchecked"].assign(_a=df["gap_pct"].abs())
        if args.gap_dir != "both":
            x = x[(x["gap_pct"] > 0) == (args.gap_dir == "up")]
        x = x[x["_a"] >= args.min_gap].sort_values(["_a", "date", "symbol"], ascending=[False, True, True])
        if args.sample > 0:
            x = x.sample(n=min(args.sample, len(x)), random_state=args.seed).sort_values(["date", "symbol"])
        if args.per_month > 0:
            x = x.assign(_m=pd.to_datetime(x["date"]).dt.to_period("M"))
            x = x.groupby("_m", group_keys=False).head(args.per_month)
            x = x.sort_values(["_m", "_a"], ascending=[True, False])
        x = x.head(max(args.n, args.sample))
        print(f"{int((df['web_cat'] == 'unchecked').sum())} untagged of {len(df)} discovery events")
        for _, r in x.iterrows():
            print(f"{r['symbol']},{r['date']:%Y-%m-%d},{r['gap_pct']:+.1%}")
    elif args.cmd == "inspect-open":
        from research_desk import build
        from research_desk.features import _regular
        home = config.rd_home()
        f = Path(args.file)
        lines = [x.strip() for x in f.read_text().splitlines()] if f.exists() else []
        for line in (x for x in lines if x and not x.startswith("#")):
            sym, day = [x.strip() for x in line.split(",")[:2]]
            m = build.load_minutes(home, sym, day)
            if m is None or m.empty:
                print(f"{sym} {day}: no minute file")
                continue
            d = pd.Timestamp(day).date()
            reg = _regular(m, d)
            pre = m[(m["t"].dt.date == d) & (m["t"] < reg["t"].iloc[0])] if len(reg) else m.iloc[0:0]
            print(f"{sym} {day}")
            if len(pre):
                r = pre.iloc[-1]
                print(f"  last premarket {r['t']:%H:%M} c={r['c']} v={int(r['v'])}")
            for _, r in reg.head(args.minutes).iterrows():
                print(f"  {r['t']:%H:%M} o={r['o']} h={r['h']} l={r['l']} c={r['c']} v={int(r['v'])} vw={r.get('vw')}")
    elif args.cmd == "probe-options":
        # Call vs put volume needs historical option bars. One small request per contract;
        # prints status and bar counts only (never credentials).
        from research_desk.alpaca import Client
        c = Client()
        out = {}
        for sym, start, end in [("SPY240119C00470000", "2024-01-02", "2024-01-19"),
                                ("SPY240315C00500000", "2024-02-01", "2024-03-15"),
                                ("SPY250620C00600000", "2025-05-01", "2025-06-20")]:
            try:
                j = c._get("/v1beta1/options/bars", {"symbols": sym, "timeframe": "1Day",
                                                     "start": start, "end": end, "limit": 1000})
                out[sym] = {"ok": True, "bars": len((j.get("bars") or {}).get(sym, []))}
            except Exception as ex:  # report, do not fail the nightly run
                out[sym] = {"ok": False, "error": str(ex)}
        print(json.dumps({"probe_options": out}))
        # News history: run 2 got zero articles for every month before 2026-04.
        # Try the same window several ways to find which parameter (or the plan) limits it.
        news = {}
        base = {"start": "2024-05-20T00:00:00Z", "end": "2024-05-25T00:00:00Z", "limit": 50,
                "include_content": "false"}
        for name, extra in [("AAPL_asc", {"symbols": "AAPL", "sort": "asc"}),
                            ("AAPL_desc", {"symbols": "AAPL", "sort": "desc"}),
                            ("NVDA_nosort", {"symbols": "NVDA"}),
                            ("all_symbols", {}),
                            ("AAPL_no_range", {"symbols": "AAPL", "start": None, "end": None}),
                            ("AAPL_date_only", {"symbols": "AAPL", "start": "2024-05-20", "end": "2024-05-25"})]:
            q = {k: v for k, v in {**base, **extra}.items() if v is not None}
            try:
                j = c._get("/v1beta1/news", q)
                rows = j.get("news") or []
                news[name] = {"ok": True, "n": len(rows),
                              "first": rows[0].get("created_at") if rows else None,
                              "last": rows[-1].get("created_at") if rows else None}
            except Exception as ex:
                news[name] = {"ok": False, "error": str(ex)}
        print(json.dumps({"probe_news": news}))
    elif args.cmd == "forward":
        from research_desk import forward
        from research_desk.alpaca import Client
        cl = Client()
        root = config.FORWARD_DIR
        res = forward.step(cl, pd.Timestamp.now(tz="UTC"), root)
        rows = forward.read_rows(root / "decisions.csv")
        if rows:
            start = pd.Timestamp(rows[0]["date"]).tz_localize("America/New_York")
            daily = cl.bars(forward.ETFS, "1Day", start - pd.Timedelta(days=10), pd.Timestamp.now(tz="UTC"))
            v2 = forward.read_rows(root / forward.V2_FILE) if (root / forward.V2_FILE).exists() else None
            (root / "report.md").write_text(forward.report(rows, daily, v2))
        if res["actions"] and args.alert_file:
            Path(args.alert_file).write_text(forward.alert(res["actions"]))
        print(json.dumps({k: v for k, v in res.items() if k != "actions"} | {"actions": len(res["actions"])}))
    elif args.cmd == "report":
        out = config.REPORTS_DIR / {"bias": "bias_tree.md", "scalp": "scalp_tree.md",
                                      "proxy": "proxy_tree.md", "penny": "penny_tree.md",
                                      "levels": "levels_tree.md",
                                      "events": "events_tree.md", "every": "every_tree.md"}.get(args.stage, "tree.md")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(T.report(T.load(_tree_path(args.stage))))
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
