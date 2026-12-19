"""The non-equity futures event algorithms (qc/fut_*.py), run locally on a stub of QC's
AlgorithmImports: rule signs and windows, and costs pinned to config."""
import re
import sys
import types
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

from research_desk import config, futures_event_stats
from research_desk.qc import run_qc

QC = Path(run_qc.__file__).parent


def _load(name, cls):
    stub = types.ModuleType("AlgorithmImports")

    class QCAlgorithm:
        def __init__(self):
            self.stats = {}

        def set_runtime_statistic(self, k, v):
            self.stats[k] = v

        def log(self, _):
            pass
    stub.QCAlgorithm = QCAlgorithm
    saved = {k: sys.modules.get(k) for k in ("AlgorithmImports", "futures_event_stats")}
    sys.modules.update({"AlgorithmImports": stub, "futures_event_stats": futures_event_stats})
    try:
        ns = {}
        exec(compile((QC / f"{name}.py").read_text(), name, "exec"), ns)
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    a = ns[cls]()
    return a, ns


def _lines(a):
    return [v for k, v in sorted(a.stats.items()) if k.startswith("L")]


def test_treasury_rules_pass_when_zn_falls_into_every_cluster_and_recovers_after():
    a, ns = _load("fut_treasury", "FutTreasury")
    clusters = [tok.split(":")[0].split("-") for tok in ns["CLUSTERS"].split(";")]
    in_cl, last = set(), set()
    for x, y in clusters:
        d0, d1 = pd.Timestamp(x).date(), pd.Timestamp(y).date()
        in_cl |= {d.date() for d in pd.bdate_range(d0, d1)}
        last.add(d1)
    px, a.close = 110.0, {}
    import numpy as np
    rng = np.random.default_rng(0)
    after = False
    for d in pd.bdate_range("2023-12-01", "2025-07-15"):
        d = d.date()
        px *= 1 + rng.normal(0, 0.002) + (-0.003 if d in in_cl else 0) + (0.003 if after else 0)
        after = d in last
        a.close[d] = px
    a.on_end_of_algorithm()
    lines = _lines(a)
    assert any(l.startswith("S T1") and l.endswith("PASS") for l in lines), lines
    assert any(l.startswith("S T2") and l.endswith("PASS") for l in lines), lines
    assert a.stats["clusters_missing"] == "0"


def test_eia_follow_and_fade_signs():
    a, ns = _load("fut_eia", "FutEia")
    d = date(2024, 3, 6)  # a Wednesday in a week without a federal holiday
    a.px = {("CL", d): {(10, 29): (80, 80.0), (10, 34): (80, 80.4), (10, 35): (80.4, 80.4), (11, 30): (81.2, 81)}}
    up = a._row("CL", d, "E1", 1, False)
    down = a._row("CL", d, "E2", -1, False)
    assert up["gross"] > 0 and abs(up["gross"] + down["gross"]) < 1e-9
    assert ns["holiday_week_through"](date(2024, 6, 19), 2) and not ns["holiday_week_through"](d, 2)


def test_gold_fix_time_follows_the_london_clock():
    _, ns = _load("fut_gold", "FutGold")
    assert ns["fix_et"](date(2024, 6, 5)) == datetime(2024, 6, 5, 10, 0)   # BST vs EDT: 5 h
    assert ns["fix_et"](date(2024, 3, 13)) == datetime(2024, 3, 13, 11, 0)  # US on DST, UK not yet: 4 h


def test_roll_spread_row_is_short_front_long_second():
    a, _ = _load("fut_roll", "FutRoll")
    f, s = "F", "S"
    a.snap = {date(2024, 3, 6): {"pair": (f, s), "px": {f: 80.0, s: 79.0}, "ba": 1.0},
              date(2024, 3, 7): {"pair": (f, s), "px": {f: 79.2, s: 79.0}, "ba": 1.0}}
    rows = []
    import types as _t
    ns_an = a.on_end_of_algorithm.__globals__
    real = ns_an["analyze"]
    ns_an["analyze"] = lambda r, rules: rows.extend(r) or []
    try:
        a.on_end_of_algorithm()
    finally:
        ns_an["analyze"] = real
    assert len(rows) == 1 and rows[0]["gross"] > 0  # the front fell 1%, the second flat


def test_algorithm_costs_match_config():
    c = config.FUTURES_EVENT_COST_BPS
    src = {n: (QC / f"{n}.py").read_text() for n in ("fut_treasury", "fut_eia", "fut_gold", "fut_roll")}
    assert re.search(r"^COST = ([\d.]+)", src["fut_treasury"], re.M).group(1) == str(c["ZN"])
    assert eval(re.search(r"^COST = (\{.*\})", src["fut_eia"], re.M).group(1)) == {"CL": c["MCL"], "NG": c["NG"]}
    assert re.search(r"^COST = ([\d.]+)", src["fut_gold"], re.M).group(1) == str(c["MGC"])
    assert re.search(r"^LEG = ([\d.]+)", src["fut_roll"], re.M).group(1) == str(c["CL"])
    for n, s in src.items():
        assert run_qc.shared_imports(s) == ["futures_event_stats"], n


def _eia_bars(move_up, out_up):
    """One session's four bars: the 10:30-10:35 move up/down, then 10:35 -> 11:30 up/down 0.5%."""
    c34 = 80.4 if move_up else 79.6
    return {(10, 29): (80.0, 80.0), (10, 34): (80.0, c34), (10, 35): (c34, c34),
            (11, 30): (c34 * (1.005 if out_up else 0.995), c34)}


def test_e1v_row_is_e1s_row_and_the_window_is_validation_only():
    val, vns = _load("fut_eia_val", "FutEiaVal")
    disc, _ = _load("fut_eia", "FutEia")
    d = date(2025, 7, 9)
    for mu in (True, False):
        for ou in (True, False):
            p = _eia_bars(mu, ou)
            disc.px = {("CL", d): p}
            assert abs(vns["e1_gross"](p) - disc._row("CL", d, "E1", 1, False)["gross"]) < 1e-9
    src = (QC / "fut_eia_val.py").read_text()
    assert vns["START"] == (2025, 7, 1) and vns["END"] == (2025, 12, 31)
    assert not re.search(r"date\(2024|date\(2026|\(2024,|\(2026,", src)
    assert vns["COST"] == config.FUTURES_EVENT_COST_BPS["MCL"]
    assert run_qc.shared_imports(src) == []


def test_e1v_verdict_passes_a_planted_edge_and_fails_one_below_its_control():
    import random
    rnd = random.Random(0)
    days = [d.date() for d in pd.bdate_range("2025-07-01", "2025-12-31")]

    def run(event_right, ctl_right):
        a, _ = _load("fut_eia_val", "FutEiaVal")
        a.px = {}
        for d in days:
            right = rnd.random() < (event_right if d.weekday() == 2 else ctl_right)
            up = rnd.random() < 0.5
            a.px[d] = _eia_bars(up, up if right else not up)
        a.on_end_of_algorithm()
        return a.stats["E1v"]
    assert run(0.85, 0.5).endswith("PASS")
    assert run(0.85, 0.97).endswith("FAIL")  # the control days follow-through even more
