"""scalp_flow_stats: the options-flow screen's pre-registered analysis (runs in QC and locally)."""
import re
from pathlib import Path

import numpy as np
import pandas as pd

from research_desk import config, scalp_flow_stats as S
from research_desk.qc import run_qc

COSTS = {"SPY": 0.9, "QQQ": 0.5}


def _rows(days, seed=0, edge=0.0):
    rng = np.random.default_rng(seed)
    out = []
    for d in pd.bdate_range("2024-01-02", periods=days):
        for s in ("SPY", "QQQ"):
            r = {"date": d, "sym": s, "pc60": rng.uniform(.6, 1.6), "pcd": rng.uniform(.6, 1.6),
                 "s0": rng.uniform(.2, .7), "oc": rng.normal(0, 80), "tr90": rng.normal(0, 40)}
            for k in S.DECS:
                r.update({f"ag{k}": rng.uniform(-1, 1), f"mom{k}": rng.normal(0, 20),
                          f"r30_{k}": rng.normal(0, 20), f"r60_{k}": rng.normal(0, 30) if k < 330 else np.nan,
                          f"eod{k}": rng.normal(0, 50)})
            out.append(r)
    df = pd.DataFrame(out)
    if edge:  # plant C9a: after a put-heavy 10:30 (vs the prior 20 days), the next hour rises
        med = df.groupby("sym").pc60.transform(lambda s: s.shift(1).rolling(20, min_periods=10).median())
        hot = (df.pc60 / med) >= 1.2
        df.loc[hot, "r60_60"] = df.loc[hot, "r60_60"] + edge
    return df


def test_rule_under_min_n_is_reported_underpowered_and_never_scored():
    lines = S.analyze(_rows(60), COSTS)  # 60 sessions: C13 / C14 deciles hold ~6-12 rows
    under = [l for l in lines if "UNDERPOWERED" in l]
    assert any(S.C14 in l for l in under) and any("C13" in l for l in under)
    assert not any(l.startswith("S C13") or l.startswith(f"S {S.C14}") for l in lines)


def test_planted_edge_passes_and_noise_does_not():
    noise = S.analyze(_rows(390, seed=1), COSTS)
    assert not any(l.endswith("PASS") for l in noise), [l for l in noise if l.endswith("PASS")]
    planted = S.analyze(_rows(390, seed=1, edge=40.0), COSTS)
    hits = [l for l in planted if l.endswith("PASS")]
    assert len(hits) == 1 and hits[0].startswith("S C9a"), hits


def test_run_qc_uploads_it_and_the_algorithm_charges_config_micro_costs():
    assert run_qc.SHARED["scalp_flow_stats"].name == "scalp_flow_stats.py"
    src = (Path(run_qc.__file__).parent / "scalp_flow.py").read_text()
    assert run_qc.shared_imports(src) == ["scalp_flow_stats"]
    m = re.search(r"^COSTS = (\{.*\})", src, re.M)
    assert m and eval(m.group(1)) == {s: config.MICRO_COST_BPS[s] for s in ("SPY", "QQQ")}
