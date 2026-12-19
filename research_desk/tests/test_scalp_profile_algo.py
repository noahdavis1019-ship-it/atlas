"""qc/scalp_profile.py's path simulation, run locally against a stub of QC's AlgorithmImports:
a touch of VAL that reaches the POC wins, one that reaches the stop loses, a bar that reaches both
counts as the stop, and a gap through the stop fills at the bar's open."""
import math
import re
import sys
import types
from pathlib import Path

from research_desk import config, market_levels, scalp_profile_stats

SRC = Path(__file__).resolve().parents[1] / "qc" / "scalp_profile.py"
NAN = float("nan")


def _algo():
    stub = types.ModuleType("AlgorithmImports")

    class QCAlgorithm:
        pass
    stub.QCAlgorithm = QCAlgorithm
    stub.Resolution = stub.DataNormalizationMode = types.SimpleNamespace(MINUTE=1, RAW=1)
    saved = {k: sys.modules.get(k) for k in ("AlgorithmImports", "market_levels", "scalp_profile_stats")}
    sys.modules.update({"AlgorithmImports": stub, "market_levels": market_levels,
                        "scalp_profile_stats": scalp_profile_stats})
    try:
        ns = {}
        exec(compile(SRC.read_text(), str(SRC), "exec"), ns)
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    a = ns["ScalpProfile"].__new__(ns["ScalpProfile"])
    a.cnt = {}
    return a


def _path(lows_highs, base=100.0):
    """A session flat at `base`, with (k, low, high, open) overrides."""
    A = {x: [base] * 390 for x in ("o", "h", "l", "c")}
    for k, lo, hi, op in lows_highs:
        A["l"][k], A["h"][k], A["o"][k] = lo, hi, op
        A["c"][k] = (lo + hi) / 2
    return A


def test_val_touch_then_poc_wins_at_the_poc():
    a = _algo()
    # VAL 99.5, POC 100.5: bar 40 dips to 99.4 (touch), enters 100.0 at bar 41, bar 50 reaches 100.6
    A = _path([(40, 99.4, 100.0, 100.0), (50, 100.0, 100.6, 100.0)])
    ret, ctl = a._sim(A, 1, 99.5, 100.5, 0.5)
    assert math.isclose(ret, (100.5 / 100.0 - 1) * 1e4)


def test_stop_first_when_one_bar_reaches_both_and_a_gap_fills_at_the_open():
    a = _algo()
    A = _path([(40, 99.4, 100.0, 100.0), (50, 98.9, 100.6, 100.0)])  # stop 99.0 and POC 100.5 both
    ret, _ = a._sim(A, 1, 99.5, 100.5, 0.5)
    assert math.isclose(ret, (99.0 / 100.0 - 1) * 1e4)
    A = _path([(40, 99.4, 100.0, 100.0), (50, 98.0, 98.6, 98.5)])  # opens through the stop at 98.5
    ret, _ = a._sim(A, 1, 99.5, 100.5, 0.5)
    assert math.isclose(ret, (98.5 / 100.0 - 1) * 1e4)


def test_algorithm_charges_config_micro_costs():
    m = re.search(r"^COSTS = (\{.*\})", SRC.read_text(), re.M)
    assert m and eval(m.group(1)) == {s: config.MICRO_COST_BPS[s] for s in ("SPY", "QQQ")}
