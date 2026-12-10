"""python -m research_desk.cli <command>

  seed                      add the root ideas (once; existing ids are left alone)
  add --id ... --filter ... --side ... --decision ... --hold ... --rationale ... [--parent ...]
  build [--max-events N]    fetch data, build features (needs Alpaca credentials)
  evaluate --window discovery|validation|holdout [--full]
                            discovery uses the committed table unless --full;
                            validation / holdout need --full (CI cache only)
  watchlist                 write reports/watchlist/<last session>.md (needs --full table)
  report                    write reports/tree.md
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from datetime import date

import pandas as pd

from research_desk import config, tree as T

# Root ideas. Each is a question, not a belief: the tree prunes what the data rejects.
SEEDS = [
    dict(id="R0", filter="True", side="with_gap", decision="open", hold="eod",
         rationale="Baseline: do 2%+ catalyst gaps continue intraday on average? Every other open/eod node is judged against this."),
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
]


def _table(full: bool) -> pd.DataFrame:
    from research_desk.build import load_table
    return load_table(full)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="research_desk")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("seed")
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
    sub.add_parser("report")
    args = ap.parse_args(argv)

    if args.cmd == "seed":
        tree = T.load()
        have = {n["id"] for n in tree["nodes"]}
        added = [s["id"] for s in SEEDS if s["id"] not in have]
        for s in SEEDS:
            if s["id"] in added:
                T.add_node(tree, origin="seed", **s)
        T.save(tree)
        print(f"seed: added {len(added)} {added}, kept {len(SEEDS) - len(added)}")
    elif args.cmd == "add":
        tree = T.load()
        n = T.add_node(tree, id=args.id, filter=args.filter, side=args.side, decision=args.decision,
                       hold=args.hold, rationale=args.rationale, parent=args.parent)
        df = _table(False)
        if not df.empty:
            T.validate_spec(n, df.columns)  # refuse look-ahead columns before saving
        T.save(tree)
        print(f"added {n['id']}")
    elif args.cmd == "build":
        from research_desk import build
        print(json.dumps(build.run(args.max_events), indent=1, default=str))
    elif args.cmd == "evaluate":
        if args.window != "discovery" and not args.full:
            print("validation / holdout need --full (the CI cache); refusing", file=sys.stderr)
            return 2
        df = _table(args.full)
        tree = T.load()
        counts = T.evaluate(tree, df, args.window)
        T.save(tree)
        print(json.dumps({"window": args.window, **counts}))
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
    elif args.cmd == "report":
        out = config.REPORTS_DIR / "tree.md"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(T.report(T.load()))
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
