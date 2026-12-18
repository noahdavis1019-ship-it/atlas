"""The hypothesis tree: every idea tested, how it did, and what grew from it.

A node is one testable idea:
  filter   pandas query over the feature table, e.g. "news_cat == 'earnings' and pre_above_ema50 == 1"
  side     long | short | with_gap | against_gap
  decision    open | or15 | close       (decision point, see features.py)
  hold  1030 | eod | d1 | d2 | d5
  parent   id of the node it refines (None for a root)
  rationale  WHY this should work: the market mechanism, in one or two sentences

Lifecycle (status):
  proposed -> (discovery) too_few | pruned | promising
  promising -> (head-of-desk review, DESK.md) approved | parked
  promising + approved -> (validation, CI only) validated | failed_validation
  validated -> (holdout, CI only, once) holdout_pass | holdout_fail

Rules the code enforces:
  * a filter may only use columns known at the node's decision (features.allowed_columns)
  * a node's spec is frozen once evaluated; a changed idea is a new child node
  * holdout runs at most once per node, ever
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from research_desk import config
from research_desk.features import HOLDS, allowed_columns

SIDES = ("long", "short", "with_gap", "against_gap")
SPEC_KEYS = ("filter", "side", "decision", "hold")


class TreeError(ValueError):
    pass


# ------------------------------------------------------------------ persistence
def load(path: Optional[Path] = None) -> Dict:
    path = path or config.TREE_FILE  # read at call time so tests can redirect it
    if not path.exists():
        return {"nodes": []}
    return json.loads(path.read_text())


def save(tree: Dict, path: Optional[Path] = None) -> None:
    path = path or config.TREE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(tree, indent=1, default=str) + "\n")


def spec_hash(node: Dict) -> str:
    raw = json.dumps({k: node[k] for k in SPEC_KEYS}, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:12]


def by_id(tree: Dict) -> Dict[str, Dict]:
    return {n["id"]: n for n in tree["nodes"]}


def add_node(tree: Dict, *, id: str, filter: str, side: str, decision: str, hold: str,
             rationale: str, parent: Optional[str] = None, origin: str = "loop") -> Dict:
    nodes = by_id(tree)
    if id in nodes:
        raise TreeError(f"node {id} exists; a changed idea needs a new id")
    if parent is not None and parent not in nodes:
        raise TreeError(f"parent {parent} not found")
    # A child refines its parent: its stored filter always contains the parent's
    # conditions (a child that dropped them would test a different population).
    pf = nodes[parent]["filter"].strip() if parent is not None else "True"
    if pf not in ("", "True") and not filter.strip().startswith(f"({pf})"):
        filter = f"({pf}) and ({filter.strip()})"
    node = {"id": id, "parent": parent, "filter": filter, "side": side, "decision": decision,
            "hold": hold, "rationale": rationale, "origin": origin,
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "status": "proposed", "results": {}}
    validate_spec(node, columns=None)
    tree["nodes"].append(node)
    return node


def _review(tree: Dict, node_id: str, decision: str, **kw) -> Dict:
    node = by_id(tree).get(node_id)
    if node is None:
        raise TreeError(f"node {node_id} not found")
    if node["status"] == "parked":
        raise TreeError(f"node {node_id} is parked; a revived idea needs a new id")
    node["review"] = {"decision": decision,
                      "on": datetime.now(timezone.utc).isoformat(timespec="seconds"), **kw}
    return node


def approve(tree: Dict, node_id: str, note: str = "") -> Dict:
    """Head-of-desk risk review passed: real reason, not a duplicate, not crash-only, tradeable."""
    return _review(tree, node_id, "approved", note=note)


def park(tree: Dict, node_id: str, reason: str) -> Dict:
    """Review failed: the node stops here with its reason; validation is never spent on it."""
    if not reason.strip():
        raise TreeError("parking needs a reason")
    node = _review(tree, node_id, "parked", reason=reason)
    node["status"] = "parked"
    return node


# ------------------------------------------------------------------ validation
def filter_names(expr: str) -> set:
    try:
        t = ast.parse(expr, mode="eval")
    except SyntaxError as e:
        raise TreeError(f"filter does not parse: {e}") from e
    return {n.id for n in ast.walk(t) if isinstance(n, ast.Name)} - {"True", "False"}


def validate_spec(node: Dict, columns) -> None:
    if node["side"] not in SIDES:
        raise TreeError(f"side {node['side']!r} not in {SIDES}")
    if node["decision"] not in HOLDS:
        raise TreeError(f"decision {node['decision']!r} not in {tuple(HOLDS)}")
    if node["hold"] not in HOLDS[node["decision"]]:
        raise TreeError(f"hold {node['hold']!r} not valid for decision {node['decision']!r}")
    names = filter_names(node["filter"])
    if columns is not None:
        allowed = allowed_columns(node["decision"], columns)
        future = sorted(names - allowed)
        if future:
            raise TreeError(f"node {node['id']}: filter uses columns not known at decision "
                            f"{node['decision']!r} (or not in the table): {future}")


# ------------------------------------------------------------------ statistics
def net_returns(df: pd.DataFrame, side: str, decision: str, hold: str, adjusted: bool = True) -> pd.Series:
    """Signed return after cost. adjusted: score the SPY-adjusted xout_* column when the
    table has it (market.py); raw out_* otherwise."""
    col = f"out_{decision}_{hold}"
    if adjusted and config.MARKET_ADJUST and f"x{col}" in df.columns:
        col = f"x{col}"
    r = df[col]
    sign = {"long": 1, "short": -1}.get(side)
    s = df["gap_dir"].replace(0, 1) * (1 if side == "with_gap" else -1) if sign is None else sign
    if "cost_bps" in df.columns:  # proxy.py: each row's own contract cost
        cost = df["cost_bps"].astype(float)
    else:
        cost = config.SCALP_COST_BPS if decision in SCALP_DECISIONS else config.COST_BPS
    return (r * s - cost / 1e4).dropna()


def stats(x: pd.Series, dates: Optional[pd.Series] = None) -> Dict:
    """n, mean, median, hit rate, naive t, and with dates the date-clustered t.

    t_day: trades on the same session share that day's market move, so they are not
    independent. Standard error clustered by session (sum of each day's residuals,
    small-sample factor G/(G-1)); equals the naive t when there is one trade a day."""
    n = int(len(x))
    if n == 0:
        return {"n": 0}
    sd = float(x.std(ddof=1)) if n > 1 else float("nan")
    t = float(x.mean() / (sd / math.sqrt(n))) if n > 1 and sd > 0 else float("nan")
    out = {"n": n, "mean_bps": round(float(x.mean()) * 1e4, 1),
           "median_bps": round(float(x.median()) * 1e4, 1),
           "hit": round(float((x > 0).mean()), 3), "t": round(t, 2)}
    if dates is not None:
        g = (x - x.mean()).groupby(pd.to_datetime(dates.values)).sum()
        days = int(len(g))
        var = float((g ** 2).sum()) / n ** 2 * days / (days - 1) if days > 1 else float("nan")
        out["days"] = days
        out["t_day"] = round(float(x.mean()) / math.sqrt(var), 2) if var == var and var > 0 else float("nan")
    return out


# Stage 1 (daily) holds overlap: 5-day holds entered on neighbouring days share most of their
# path, so they cluster by week, and 10 / 20-day holds by month; shorter holds by session.
# (Entry-stage d5 holds still cluster by session; changing that would re-grade every node.)
SCALP_DECISIONS = {"t0945", "t1000", "t1030", "t1100", "t1400", "t1500", "t1530"}
CLUSTER_FREQ = {("dopen", "d5"): "W", ("dclose", "d5"): "W", ("dopen", "d10"): "M",
                ("dclose", "d10"): "M", ("dopen", "d20"): "M", ("dclose", "d20"): "M"}


def rstats(df: pd.DataFrame, side: str, decision: str, hold: str, adjusted: bool = True) -> Dict:
    """stats of net_returns, clustered by session date (or week / month, CLUSTER_FREQ)."""
    x = net_returns(df, side, decision, hold, adjusted)
    if "date" not in df.columns:
        return stats(x, None)
    d = pd.to_datetime(df.loc[x.index, "date"])
    f = CLUSTER_FREQ.get((decision, hold))
    if f:
        d = d.dt.to_period(f).dt.start_time
    out = stats(x, d)
    return out


def gate_t(s: Dict) -> float:
    """The t the gates use: date-clustered when known (config.T_CLUSTER), else naive."""
    td = s.get("t_day", float("nan"))
    return td if (config.T_CLUSTER and td == td) else s.get("t", float("nan"))


def select(df: pd.DataFrame, expr: str) -> pd.DataFrame:
    if expr.strip() in ("", "True"):
        return df
    return df.query(expr, engine="python")


def measure(node: Dict, df: pd.DataFrame, parent: Optional[Dict]) -> Dict:
    """Stats of node vs its parent's selection and vs all events (control), same side/decision/hold."""
    side, decision, hold_ = node["side"], node["decision"], node["hold"]
    sel = select(df, node["filter"])
    res = {"node": rstats(sel, side, decision, hold_),
           "node_raw": rstats(sel, side, decision, hold_, adjusted=False),
           "control": rstats(df, side, decision, hold_)}
    if parent is not None:
        # The parent idea as it was specified (its own side / decision / hold): a child
        # that only changes the hold must beat the parent's result, not a copy of itself.
        res["parent"] = rstats(select(df, parent["filter"]), parent["side"],
                                          parent["decision"], parent["hold"])
    if len(sel):
        mid = df["date"].sort_values().iloc[len(df) // 2]
        res["half1"] = rstats(sel[sel["date"] < mid], side, decision, hold_)
        res["half2"] = rstats(sel[sel["date"] >= mid], side, decision, hold_)
        res["ex_crash"] = rstats(ex_crash(sel), side, decision, hold_)
    return res


def _mean(r: Dict, k: str) -> float:
    return r.get(k, {}).get("mean_bps", float("nan"))


def ex_crash_ok(res: Dict) -> bool:
    """The idea must pass T_MIN on its own without config.CRASH (Noah, 2026-12-11): most
    2026-12-10 winners came from the 2025-03/04 sell-off. The crash is ~2 of 18 discovery
    months, so dropping it costs a real edge only ~6% of its t. Results measured before
    this gate have no ex_crash entry and are judged when next measured."""
    ex = res.get("ex_crash")
    if ex is None:
        return True
    return ex.get("n", 0) >= config.MIN_N and ex.get("mean_bps", 0) > 0 and gate_t(ex) >= config.T_MIN


def discovery_status(res: Dict) -> str:
    s = res["node"]
    if s.get("n", 0) < config.MIN_N:
        return "too_few"
    # A node that selects every event IS the control; it is judged on its own mean.
    is_control = s["n"] == res["control"].get("n")
    ok = (s["mean_bps"] > 0 and gate_t(s) >= config.T_MIN
          and (is_control or s["mean_bps"] > _mean(res, "control"))
          and ("parent" not in res or s["mean_bps"] > _mean(res, "parent"))
          and _mean(res, "half1") > 0 and _mean(res, "half2") > 0
          and ex_crash_ok(res))
    return "promising" if ok else "pruned"


def window(df: pd.DataFrame, name: str) -> pd.DataFrame:
    lo, hi = config.WINDOWS[name]
    d = pd.to_datetime(df["date"])
    return df[(d >= pd.Timestamp(lo)) & (d <= pd.Timestamp(hi))]


# ------------------------------------------------------------------ evaluation
def evaluate(tree: Dict, df: pd.DataFrame, which: str, today: Optional[date] = None) -> Dict:
    """Evaluate nodes for one window. Returns counters (attempted/succeeded/skipped by reason).

    discovery : nodes with status proposed (and promising/too_few/pruned re-measured
                when the discovery table grew; spec must be unchanged)
    validation: promising nodes without a validation result
    holdout   : validated nodes without a holdout result (once, ever)
    """
    nodes = by_id(tree)
    w = window(df, which)
    counts = {"attempted": 0, "succeeded": 0, "skipped": {}, "rows_in_window": int(len(w))}
    if w.empty:
        # A missing table is a data outage, not a failed idea: no status changes.
        counts["skipped"]["window_empty"] = len(tree["nodes"])
        return counts

    def skip(reason):
        counts["skipped"][reason] = counts["skipped"].get(reason, 0) + 1

    for node in tree["nodes"]:
        h = spec_hash(node)
        frozen = node["results"].get("spec_hash")
        if frozen and frozen != h:
            raise TreeError(f"node {node['id']} spec changed after evaluation; add a child instead")
        regrade = (which == "discovery" and node["status"] not in ("proposed", "too_few", "pruned", "promising")
                   and node["results"].get("rules") != config.RULES and "discovery" in node["results"])
        if which == "discovery" and node["status"] not in ("proposed", "too_few", "pruned", "promising") and not regrade:
            skip("past_discovery"); continue
        if which == "validation" and (node["status"] != "promising" or "validation" in node["results"]):
            skip("not_eligible"); continue
        if which == "validation" and (node.get("review") or {}).get("decision") != "approved":
            skip("awaiting_review"); continue  # validation is spent once: only on reviewed ideas
        if which == "holdout" and (node["status"] != "validated" or "holdout" in node["results"]):
            skip("not_eligible"); continue
        counts["attempted"] += 1
        try:
            validate_spec(node, w.columns)
        except TreeError as e:
            node["status"], node["results"]["error"] = "invalid", str(e)
            skip("invalid_spec"); continue
        parent = nodes.get(node["parent"]) if node["parent"] else None
        res = measure(node, w, parent)
        if which in ("validation", "holdout") and res["node"].get("n", 0) < config.VAL_MIN_N:
            # Too few trades with a known outcome yet (e.g. 2026 events whose 5-day exit
            # has not happened). Not a result: wait for data instead of spending the
            # node's one validation / holdout look on nothing (F2, F2.1 on 2026-12-10).
            skip("too_few_outcomes"); continue
        res["window"] = which
        res["evaluated"] = (today or date.today()).isoformat()
        prev = node["results"].get(which)
        same = lambda r: {k: v for k, v in (r or {}).items() if k != "evaluated"}
        if prev and node["results"].get("spec_hash") == h and same(prev) == same(res):
            res["evaluated"] = prev.get("evaluated", res["evaluated"])  # unchanged: keep the first date
        node["results"]["spec_hash"] = h
        node["results"][which] = res
        s = res["node"]
        if which == "discovery":
            node["results"]["rules"] = config.RULES
            status = discovery_status(res)
            if regrade:
                # Scoring rules changed since this node passed discovery. Still passes: keep
                # its validation / holdout. Fails now: back to discovery status, and its later
                # results are kept as superseded (F2, F2.1 on 2026-12-11).
                if status != "promising":
                    sup = node["results"].setdefault("superseded", {})
                    for later in ("validation", "holdout"):
                        if later in node["results"]:
                            sup[later] = node["results"].pop(later)
                    node["status"] = status
                counts["regraded"] = counts.get("regraded", 0) + 1
            else:
                node["status"] = status
        elif which == "validation":
            ok = (s.get("n", 0) >= config.VAL_MIN_N and s["mean_bps"] > 0 and gate_t(s) >= config.VAL_T_MIN)
            node["status"] = "validated" if ok else "failed_validation"
        else:
            node["status"] = "holdout_pass" if (s.get("n", 0) >= 1 and s["mean_bps"] > 0) else "holdout_fail"
        counts["succeeded"] += 1
    return counts


# ------------------------------------------------------------------ split
def ex_crash(df: pd.DataFrame) -> pd.DataFrame:
    """Rows outside config.CRASH (the 2025-03/04 tariff sell-off). Shown beside full numbers,
    not a gate: F1.1's market part was 7.3 of 9.0 from 2025-04-08 alone."""
    d = pd.to_datetime(df["date"])
    return df[(d < pd.Timestamp(config.CRASH[0])) | (d > pd.Timestamp(config.CRASH[1]))]


def split(tree: Dict, df: pd.DataFrame, node_id: str, bins: int = 3) -> List[Dict]:
    """Decision-tree step: cut a node's events into terciles of each feature known at
    its decision (plus web_cat groups) and measure every slice, best first.

    Every slice measured is a look at the data, so tree["scans"] counts them and the
    report adds them to the expected-false-positives count."""
    node = by_id(tree)[node_id]
    side, decision, hold_ = node["side"], node["decision"], node["hold"]
    sel = select(df, node["filter"])
    allowed = (allowed_columns(decision, df.columns) & set(df.columns)) - {"symbol", "date", "gap_dir", "news_cat", "news_n"}
    rows: List[Dict] = []
    base = "" if node["filter"].strip() in ("", "True") else f"({node['filter']}) and "
    for col in sorted(allowed):
        x = sel[col]
        if col == "web_cat":
            groups = [(f"web_cat == '{v}'", sel[x == v]) for v in x.dropna().unique() if v != "unchecked"]
        elif pd.api.types.is_numeric_dtype(x) and x.nunique() > bins:
            q = x.quantile([i / bins for i in range(1, bins)]).round(4).tolist()
            groups = [(f"{col} < {q[0]}", sel[x < q[0]])]
            groups += [(f"{col} >= {a} and {col} < {b}", sel[(x >= a) & (x < b)]) for a, b in zip(q, q[1:])]
            groups.append((f"{col} >= {q[-1]}", sel[x >= q[-1]]))
        elif pd.api.types.is_numeric_dtype(x) and x.nunique() > 1:
            groups = [(f"{col} == {v}", sel[x == v]) for v in sorted(x.dropna().unique())]
        else:
            continue
        mid = sel["date"].sort_values().iloc[len(sel) // 2] if len(sel) else None
        for cond, g in groups:
            st = rstats(g, side, decision, hold_)
            if st.get("n", 0) == 0:
                continue
            h1 = rstats(g[g["date"] < mid], side, decision, hold_).get("mean_bps", float("nan"))
            h2 = rstats(g[g["date"] >= mid], side, decision, hold_).get("mean_bps", float("nan"))
            ex = rstats(ex_crash(g), side, decision, hold_)
            rows.append({"feature": col, "filter": base + cond, **st, "half1_bps": h1, "half2_bps": h2,
                         "ex_crash_n": ex.get("n", 0), "ex_crash_bps": ex.get("mean_bps", float("nan")),
                         "ex_crash_t_day": ex.get("t_day", float("nan"))})
    tree["scans"] = tree.get("scans", 0) + len(rows)
    rows.sort(key=lambda r: -(gate_t(r) if gate_t(r) == gate_t(r) else -99))
    return rows


# ------------------------------------------------------------------ report
def report(tree: Dict) -> str:
    nodes = tree["nodes"]
    kids: Dict[Optional[str], List[Dict]] = {}
    for n in nodes:
        kids.setdefault(n["parent"], []).append(n)
    tested = sum(1 for n in nodes if "discovery" in n["results"])
    scans = tree.get("scans", 0)
    lines = ["# Hypothesis tree", "",
             f"Nodes: {len(nodes)} · tested in discovery: {tested} · slices scanned by `split`: {scans} · "
             f"expected false 'promising' by chance at t>={config.T_MIN}: ~{(tested + scans) * 0.023:.1f} "
             "(validation and holdout exist to catch these)", ""]
    counts: Dict[str, int] = {}
    for n in nodes:
        counts[n["status"]] = counts.get(n["status"], 0) + 1
    lines.append("Status counts: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    lines += ["", "```"]

    def walk(pid, depth):
        for n in sorted(kids.get(pid, []), key=lambda x: x["id"]):
            d = n["results"].get("discovery", {}).get("node", {})
            v = n["results"].get("validation", {}).get("node", {})
            extra = f" | val n={v.get('n')} {v.get('mean_bps')}bps" if v else ""
            lines.append(f"{'  ' * depth}{n['id']} [{n['status']}] {n['side']} {n['decision']}->{n['hold']} "
                         f"n={d.get('n', '-')} mean={d.get('mean_bps', '-')}bps t={d.get('t', '-')} t_day={d.get('t_day', '-')}/{d.get('days', '-')}d "
                         f"hit={d.get('hit', '-')}{extra} :: {n['filter']}")
            walk(n["id"], depth + 1)

    walk(None, 0)
    lines.append("```")
    return "\n".join(lines) + "\n"
