"""scalp_profile_stats: the profile / auction screen's pre-registered analysis (QC and locally)."""
import numpy as np
import pandas as pd

from research_desk import scalp_profile_stats as S

COSTS = {"SPY": 0.9, "QQQ": 0.5}


def _data(days, seed=0, plant=0.0):
    rng = np.random.default_rng(seed)
    D, T = [], []
    for d in pd.bdate_range("2024-01-02", periods=days):
        for s in ("SPY", "QQQ"):
            D.append({"date": d, "sym": s, "oc": rng.normal(0, 80), "pcd": rng.uniform(.6, 1.6),
                      "open_side": rng.choice([-1, 0, 0, 1]), "inside60": int(rng.integers(0, 61)),
                      "r60c": rng.normal(0, 60)})
            for anc in ("prior", "s5", "swing"):
                for setup in ("val", "vah"):
                    if rng.random() < 0.5:
                        T.append({"date": d, "sym": s, "anchor": anc, "setup": setup,
                                  "ret": rng.normal(0, 25), "ctl": rng.normal(0, 60)})
    days_df, tr = pd.DataFrame(D), pd.DataFrame(T)
    if plant:  # long VAL touches after a put-heavy day / short VAH after a call-heavy day pay, prior anchor
        b = S.with_bias(days_df)[["date", "sym", "bias"]]
        m = tr.merge(b, on=["date", "sym"], how="left")
        agree = (m.anchor == "prior") & (((m.setup == "val") & (m.bias > 0)) | ((m.setup == "vah") & (m.bias < 0)))
        tr.loc[agree.values, "ret"] += plant
    return tr, days_df


def test_noise_passes_nothing_and_a_planted_bias_edge_passes_c10b():
    tr, d = _data(390, seed=4)
    noise = S.analyze(tr, d, COSTS)
    assert not any(l.endswith("PASS") for l in noise), [l for l in noise if l.endswith("PASS")]
    tr, d = _data(390, seed=4, plant=40.0)
    hits = [l for l in S.analyze(tr, d, COSTS) if l.endswith("PASS")]
    assert any(h.startswith("S C10b") for h in hits), hits
    assert not any(h.startswith(("S C10c", "S C10d", "S C11")) for h in hits), hits


def test_short_window_rules_are_underpowered_and_never_scored():
    tr, d = _data(20, seed=5)
    lines = S.analyze(tr, d, COSTS)
    under = [l.split(":")[0][2:] for l in lines if l.startswith("N ") and "UNDERPOWERED" in l]
    assert under, lines
    assert not any(l.startswith("S " + u + ":") for u in under for l in lines)
