"""qc/fut_overnight.py on a stub of QC's AlgorithmImports: the ZN clock correction, rule signs,
the noise-boundary breakout path, and costs pinned to config."""
import re
import sys
import types
from datetime import date, datetime, timedelta
from pathlib import Path

from research_desk import config, futures_event_stats, market_levels
from research_desk.qc import run_qc

SRC = Path(run_qc.__file__).parent / "fut_overnight.py"


def _algo():
    stub = types.ModuleType("AlgorithmImports")

    class QCAlgorithm:
        pass
    stub.QCAlgorithm = QCAlgorithm
    saved = {k: sys.modules.get(k) for k in ("AlgorithmImports", "futures_event_stats", "market_levels")}
    sys.modules.update({"AlgorithmImports": stub, "futures_event_stats": futures_event_stats,
                        "market_levels": market_levels})
    try:
        ns = {}
        exec(compile(SRC.read_text(), str(SRC), "exec"), ns)
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    a = ns["FutOvernight"].__new__(ns["FutOvernight"])
    a.px, a.gexd, a.cnt = {"MES": {}, "MNQ": {}, "ZN": {}}, {}, {}
    a.sym = {"MES": "MES", "MNQ": "MNQ", "ZN": "ZN"}
    return a, ns


def _session(a, d, px=100.0, step=0.0, names=("MES", "MNQ")):
    for name in names:
        for k in range(390):
            t = datetime(d.year, d.month, d.day, 9, 30) + timedelta(minutes=k)
            p = px * (1 + step) ** k
            a.px[name][t] = (p, p, p, p, 100.0)


class _Bar:
    def __init__(self, t, o, c):
        self.time, self.open, self.close, self.high, self.low, self.volume = t, o, c, max(o, c), min(o, c), 10


class _Bars(dict):
    def contains_key(self, k):
        return k in self


def test_zn_bars_are_keyed_60_minutes_later_than_qc_labels_them():
    a, ns = _algo()
    assert ns["ZN_OFFSET_MIN"] == 60
    s = types.SimpleNamespace(bars=_Bars(ZN=_Bar(datetime(2024, 1, 5, 7, 29), 110.0, 110.1)))
    a.on_data(s)
    assert datetime(2024, 1, 5, 8, 29) in a.px["ZN"] and datetime(2024, 1, 5, 7, 29) not in a.px["ZN"]


def test_release_day_follow_and_fade_signs_with_non_release_controls():
    a, _ = _algo()
    rel, other = date(2024, 1, 5), date(2024, 1, 4)  # NFP Friday; Thursday is not an 08:30 release day
    for d in (other, rel):
        _session(a, d)
        a.px["MES"][datetime(d.year, d.month, d.day, 8, 29)] = (100, 100.0, 100, 100, 1)
        a.px["MES"][datetime(d.year, d.month, d.day, 8, 34)] = (100, 101.0, 101, 100, 1)
        a.px["MES"][datetime(d.year, d.month, d.day, 8, 35)] = (101.0, 101, 101, 101, 1)
        a.px["MES"][datetime(d.year, d.month, d.day, 9, 25)] = (102.0, 102, 102, 102, 1)
    rows = a.build_rows()
    o1a = [r for r in rows if r["rule"] == "O1a"]
    ev = [r for r in o1a if not r["ctl"]]
    assert len(ev) == 1 and ev[0]["date"].date() == rel and ev[0]["gross"] > 0
    assert [r for r in rows if r["rule"] == "O1b" and not r["ctl"]][0]["gross"] < 0
    assert any(r["ctl"] and r["date"].date() == other for r in o1a)


def test_noise_boundary_breakout_goes_long_on_a_steady_rise():
    a, ns = _algo()
    flat = []
    for i in range(14):
        p = {x: [100.0 * (1 + (0.0002 if k % 2 else -0.0002)) for k in range(390)] for x in "chl"}
        p["o"] = [100.0] * 390
        p["v"] = [1.0] * 390
        flat.append(p)
    up = {x: [100.0 * 1.0001 ** k for k in range(390)] for x in "ochl"}
    up["v"] = [1.0] * 390
    total, n = ns["FutOvernight"].p1_day(up, flat)
    assert n == 1 and total > 0
    down = {x: [100.0 * 0.9999 ** k for k in range(390)] for x in "ochl"}
    down["v"] = [1.0] * 390
    total, n = ns["FutOvernight"].p1_day(down, flat)
    assert n == 1 and total > 0  # short on a steady fall also wins


def test_last_half_hour_follows_the_prior_close_to_1530_move():
    a, _ = _algo()
    d0, d1 = date(2024, 1, 3), date(2024, 1, 4)
    _session(a, d0, px=100.0)
    _session(a, d1, px=101.0, step=0.00002)  # up from yesterday's close, still rising after 15:30
    rows = [r for r in a.build_rows() if r["rule"] == "P4a" and not r["ctl"]]
    assert len(rows) == 1 and rows[0]["gross"] > 0


def test_costs_match_config_and_shared_modules_are_declared():
    src = SRC.read_text()
    assert eval(re.search(r"^COST = (\{.*?\})", src, re.M).group(1)) == {
        "MES": config.MICRO_COST_BPS["SPY"], "MNQ": config.MICRO_COST_BPS["QQQ"]}
    assert sorted(run_qc.shared_imports(src)) == ["futures_event_stats", "market_levels"]


def test_noise_bands_are_gap_adjusted_upper_from_max_open_prior_close():
    # Gap down: prior close 101, open 100, then a rise to ~100.4 by 10:00 that stays below 101 x (1 + s).
    # Open-anchored bands would call this a breakout; anchors max(open, prior close) / min(...) do not.
    a, ns = _algo()
    flat = []
    for i in range(14):
        p = {x: [100.0 * (1 + (0.0002 if k % 2 else -0.0002)) for k in range(390)] for x in "chl"}
        p["o"] = [100.0] * 390
        p["v"] = [1.0] * 390
        flat.append(p)
    day = {x: [100.0 + min(k, 30) * 0.013 for k in range(390)] for x in "ochl"}
    day["v"] = [1.0] * 390
    assert ns["FutOvernight"].p1_day(day, flat, prior_close=101.0)[1] == 0
    assert ns["FutOvernight"].p1_day(day, flat, prior_close=100.0)[1] == 1  # no gap: the same path breaks out
