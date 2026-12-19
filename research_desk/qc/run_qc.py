"""Run a QuantConnect cloud backtest of a desk algorithm and save its statistics.

QC API v2 auth: basic user_id : sha256(f"{token}:{timestamp}") plus a Timestamp header,
so the hash is made per request here. Keys come only from QC_USER_ID / QC_API_TOKEN
(GitHub secrets); nothing here prints, logs or writes them.

    python -m research_desk.qc.run_qc research_desk/qc/gap_fade_pair.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import re
import time
from pathlib import Path

import requests

API = "https://www.quantconnect.com/api/v2"
OUT = Path(__file__).resolve().parents[1] / "reports" / "qc"
POLL_S = 15            # QC compiles in seconds and backtests in minutes; 15 s keeps calls low
MAX_WAIT_S = 170 * 60  # the extended-hours variant (gap_fade_pair_moo) ran past 45 min on 2026-12-16


READ_RETRIES = 5  # five tries with 30/60/90/120 s waits ride out a few minutes of QC slowness
RETRY_S = 30


class QCError(RuntimeError):
    pass


class QC:
    def __init__(self, user_id: str, token: str, session=None):
        self.user_id, self._token = user_id, token
        self.s = session or requests.Session()

    def _auth(self):
        ts = str(int(time.time()))
        h = hashlib.sha256(f"{self._token}:{ts}".encode()).hexdigest()
        return (self.user_id, h), {"Timestamp": ts}

    def post(self, path: str, _sleep=time.sleep, **body):
        # Reads and lists retry a timeout or dropped connection (run 50189380790 died on one
        # 60 s read timeout while its backtest ran on). Creates and updates never retry: a
        # second backtests/create could start a duplicate on the one-node account.
        tries = READ_RETRIES if path.endswith(("read", "list")) else 1
        for i in range(tries):
            auth, headers = self._auth()
            try:
                r = self.s.post(f"{API}/{path}", json=body, auth=auth, headers=headers, timeout=180)
                break
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
                if i == tries - 1:
                    raise
                _sleep(RETRY_S * (i + 1))
        js = r.json()
        if not js.get("success"):
            raise QCError(f"{path}: {js.get('errors')}")
        return js


ORDER_PAGE = 100  # backtests/orders/read returns at most 100 orders per call


def orders(qc: QC, pid, bid) -> list:
    """Every order of a backtest (symbol, time, quantity, fill price, tag), paged by 100."""
    out, start = [], 0
    while True:
        page = qc.post("backtests/orders/read", projectId=pid, backtestId=bid,
                       start=start, end=start + ORDER_PAGE).get("orders") or []
        out.extend(page)
        if len(page) < ORDER_PAGE:
            return out
        start += ORDER_PAGE


LOG_PAGE = 200  # backtests/read/log: "Log lines can be read in pages up to 200 lines" (run 50279698086)


def logs(qc: QC, pid, bid) -> list:
    """Every line the algorithm logged (self.log), paged by 200. Runtime statistics cannot carry
    per-event rows: QC truncates each value at 200 characters and kept 58 of ~200 keys (run 50278507738)."""
    out, start = [], 0
    while True:
        page = qc.post("backtests/read/log", format="json", projectId=pid, backtestId=bid,
                       start=start, end=start + LOG_PAGE, query=" ").get("logs") or []
        out.extend(page)
        if len(page) < LOG_PAGE:
            return out
        start += LOG_PAGE


def _newest_project(qc: QC, algo: Path):
    """Id of this algorithm's newest QC project, or None. QC renames a duplicate project
    "<name> 1", "<name> 2", ... (real API, run 50326668370): an exact-name match saw only the
    first project of a name, so --latest re-collected stale runs. Newest = highest id: QC ids
    increase with every create (41219837 -> 41224040 on 2026-12-18)."""
    name = f"atlas-desk/{algo.stem}"
    same = re.compile(re.escape(name) + r"( \d+)?")
    projs = sorted((p for p in qc.post("projects/read").get("projects", []) if same.fullmatch(str(p.get("name")))),
                   key=lambda p: p["projectId"], reverse=True)
    if not projs:
        return None
    print(f"projects named {name}[ N]: {len(projs)}; newest "
          + ", ".join(f"{p['projectId']}={p.get('name')!r}" for p in projs[:3]), flush=True)
    return projs[0]["projectId"]


def latest(algo: Path, qc: QC, sleep=time.sleep) -> dict:
    """Wait for and collect the newest backtest of this algorithm's newest project, without
    starting one. QC keeps running a backtest after the runner stops waiting, and the account
    has one node (2026-12-16: 'no spare nodes' until the timed-out run finished)."""
    pid = _newest_project(qc, algo)
    if pid is None:
        raise QCError(f"no project named atlas-desk/{algo.stem}")
    bts = qc.post("backtests/list", projectId=pid).get("backtests", [])
    if not bts:
        raise QCError(f"project {pid} has no backtest")
    bid = max(bts, key=lambda b: b.get("created") or "")["backtestId"]
    print(f"project {pid} backtest {bid}", flush=True)
    return _collect(qc, pid, bid, algo, sleep, 0)


def stop(algo: Path, qc: QC):
    """Delete the newest backtest of this algorithm if it has not finished, freeing the
    account's one node. Returns its id, or None when there was nothing running."""
    pid = _newest_project(qc, algo)
    if pid is None:
        return None
    bts = qc.post("backtests/list", projectId=pid).get("backtests", [])
    if not bts:
        return None
    bt = max(bts, key=lambda b: b.get("created") or "")
    if bt.get("completed"):
        return None
    qc.post("backtests/delete", projectId=pid, backtestId=bt["backtestId"])
    return bt["backtestId"]


# Shared pure modules a QC algorithm may import. QC builds only the project's own files, so each
# one an algorithm imports is uploaded beside main.py (market_levels: both desks, 2026-12-19).
# scalp_flow_stats: the intraday desk's flow-screen analysis, run inside QC because QC keeps only
# 100 KB of log per backtest and per day (2026-12-19), too little to log one row per session.
SHARED = {"market_levels": Path(__file__).resolve().parent.parent / "market_levels.py",
          "scalp_flow_stats": Path(__file__).resolve().parent.parent / "scalp_flow_stats.py",
          "scalp_chain_stats": Path(__file__).resolve().parent.parent / "scalp_chain_stats.py",
          "scalp_profile_stats": Path(__file__).resolve().parent.parent / "scalp_profile_stats.py",
          "futures_event_stats": Path(__file__).resolve().parent.parent / "futures_event_stats.py",
          # odte_core: v1's 0DTE fills / risk / cell statistics, shared by the event desk's v2 algorithms
          "odte_core": Path(__file__).resolve().parent.parent / "odte_core.py",
          # ev_iv_ramp_win_a/_b: the swing desk's M6 window lists, plain text, split to stay < 64k chars
          "ev_iv_ramp_win_a": Path(__file__).resolve().parent / "ev_iv_ramp_win_a.py",
          "ev_iv_ramp_win_b": Path(__file__).resolve().parent / "ev_iv_ramp_win_b.py",
          "ev_iv_ramp_val_win_a": Path(__file__).resolve().parent / "ev_iv_ramp_val_win_a.py",
          "ev_iv_ramp_val_win_b": Path(__file__).resolve().parent / "ev_iv_ramp_val_win_b.py"}


def shared_imports(src: str) -> list:
    """Shared modules imported by an algorithm's source (import statements only, not comments)."""
    return [m for m in SHARED if re.search(rf"^\s*(from\s+{m}\s+import|import\s+{m}\b)", src, re.M)]


def run(algo: Path, qc: QC, sleep=time.sleep, project_name: str = None) -> dict:
    name = project_name or f"atlas-desk/{algo.stem}"
    pid = qc.post("projects/create", name=name, language="Py")["projects"][0]["projectId"]
    src = algo.read_text()
    qc.post("files/update", projectId=pid, name="main.py", content=src)
    for m in shared_imports(src):
        qc.post("files/create", projectId=pid, name=f"{m}.py", content=SHARED[m].read_text())
    cid = qc.post("compile/create", projectId=pid)["compileId"]
    waited = 0
    while True:
        st = qc.post("compile/read", projectId=pid, compileId=cid)
        if st.get("state") == "BuildSuccess":
            break
        if st.get("state") == "BuildError":
            raise QCError(f"compile failed: {st.get('logs')}")
        sleep(POLL_S); waited += POLL_S
        if waited > MAX_WAIT_S:
            raise QCError("compile timed out")
    bid = qc.post("backtests/create", projectId=pid, compileId=cid,
                  backtestName=f"{algo.stem} {time.strftime('%Y-%m-%d %H:%M')}")["backtest"]["backtestId"]
    print(f"project {pid} backtest {bid}", flush=True)  # to look it up if this run stops waiting
    return _collect(qc, pid, bid, algo, sleep, waited)


def _collect(qc: QC, pid, bid, algo: Path, sleep, waited: int) -> dict:
    while True:
        try:
            bt = qc.post("backtests/read", projectId=pid, backtestId=bid)["backtest"]
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError):
            # option backtests answer reads slowly while running (run 50192508408): keep waiting
            sleep(POLL_S); waited += POLL_S
            if waited > MAX_WAIT_S:
                raise QCError("backtest timed out")
            continue
        # completed can arrive before QC fills in the statistics (n40 run, 2026-12-16): wait for both
        if bt.get("completed") and (bt.get("statistics") or bt.get("error")):
            break
        if bt.get("error"):
            raise QCError(f"backtest error: {bt.get('error')}")
        sleep(POLL_S); waited += POLL_S
        if waited > MAX_WAIT_S:
            raise QCError("backtest timed out")
    # Everything but the bulky series: error / stacktrace / period show a run that stopped early
    # (first run 2026-12-16: 24.6% net with 56% annual compounding = ~6 months of 35).
    meta = {k: v for k, v in bt.items() if k not in ("charts", "rollingWindow", "orders", "statistics",
                                                      "runtimeStatistics", "totalPerformance")}
    try:
        ords = orders(qc, pid, bid)
    except QCError as e:  # the statistics still stand without the order list
        ords, meta["orders_error"] = [], str(e)
    try:
        lines = logs(qc, pid, bid)
    except QCError as e:  # likewise: a missing log does not void the statistics
        lines, meta["logs_error"] = [], str(e)
    return {"algorithm": algo.name, "project_id": pid, "backtest_id": bid, "backtest": meta, "orders": ords,
            "logs": lines,
            "statistics": bt.get("statistics", {}), "runtime_statistics": bt.get("runtimeStatistics", {})}


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    uid, tok = os.environ.get("QC_USER_ID"), os.environ.get("QC_API_TOKEN")
    if not uid or not tok:
        print("QC_USER_ID / QC_API_TOKEN not set: skipped (add them as repo secrets)")
        return 0
    algo = Path(argv[0])
    if "--stop" in argv[1:]:  # free the node: delete this algorithm's unfinished backtest
        print(f"stopped: {stop(algo, QC(uid, tok))}")
        return 0
    # --latest: collect the newest existing backtest of this algorithm instead of starting one
    res = (latest if "--latest" in argv[1:] else run)(algo, QC(uid, tok))
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / f"{time.strftime('%Y-%m-%d')}-{algo.stem}.json"
    ords = res.pop("orders")
    lines = res.pop("logs", [])
    p.write_text(json.dumps(res, indent=1, sort_keys=True))
    if ords:
        import csv
        import gzip
        rows = [{"id": o.get("id"), "time": o.get("time"), "symbol": (o.get("symbol") or {}).get("value")
                 if isinstance(o.get("symbol"), dict) else o.get("symbol"), "quantity": o.get("quantity"),
                 "price": o.get("price"), "status": o.get("status"), "tag": o.get("tag")} for o in ords]
        # stdlib only: the QC workflow installs requests alone (run 49718455635 had no pandas)
        with gzip.open(p.with_suffix(".orders.csv.gz"), "wt", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"orders saved: {len(rows)}")
    if lines:
        import gzip
        with gzip.open(p.with_suffix(".log.txt.gz"), "wt") as fh:
            fh.write("\n".join(str(x) for x in lines) + "\n")
        print(f"log lines saved: {len(lines)}")
    print(json.dumps(res["statistics"], indent=1))
    b = res["backtest"]
    print(json.dumps({k: b.get(k) for k in ("error", "stacktrace", "progress", "backtestStart", "backtestEnd",
                                             "periodStart", "periodFinish") if k in b}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
