"""scalp_chain_stats: the chain-state screen's pre-registered analysis (runs in QC and locally)."""
import numpy as np
import pandas as pd

from research_desk import scalp_chain_stats as S

COSTS = {"SPY": 0.9, "QQQ": 0.5}
KS = (0, 29, 30, 59, 60, 89, 90, 120, 149, 150, 209, 210, 239, 269, 270, 299, 300, 329, 330, 360)


def _rows(days, seed=0, plant=0.0):
    rng = np.random.default_rng(seed)
    out = []
    for d in pd.bdate_range("2024-01-02", periods=days):
        for s in ("SPY", "QQQ"):
            px = 100 * np.exp(np.cumsum(rng.normal(0, 0.0006, 390)))
            gex = rng.normal(0, 1e9)
            if plant and gex > 0:  # positive gamma days drift up after 15:00
                px[330:] *= np.exp(np.linspace(0, plant / 1e4, 60))
            r = {"date": d, "sym": s, "gex": gex, "flip": px[0] * (1 + rng.normal(0, .005)),
                 "mx": round(px[0]), "im150": rng.uniform(.002, .008), "sk15": rng.normal(.05, .01),
                 "sk60": rng.normal(.05, .01), "sk210": rng.normal(.05, .01), "vix": rng.uniform(12, 25),
                 "hi12": px[:150].max(), "lo12": px[:150].min(), "dh": px.max(), "dl": px.min(), "last": px[-1]}
            r["vix9"] = r["vix"] * rng.uniform(.8, 1.15)
            for k in KS:
                r[f"o{k}"], r[f"c{k}"] = px[k], px[k]
            out.append(r)
    return pd.DataFrame(out)


def test_noise_passes_nothing_and_a_planted_c5_edge_is_the_only_pass():
    noise = S.analyze(_rows(390, seed=2), COSTS)
    assert not any(l.endswith("PASS") for l in noise), [l for l in noise if l.endswith("PASS")]
    planted = S.analyze(_rows(390, seed=2, plant=40.0), COSTS)
    hits = [l for l in planted if l.endswith("PASS")]
    assert len(hits) == 1 and hits[0].startswith("S C5"), hits


def test_short_window_reports_underpowered_rules_and_never_scores_them():
    lines = S.analyze(_rows(40, seed=3), COSTS)
    under = [l.split(":")[0][2:] for l in lines if "UNDERPOWERED (dropped" in l and l.startswith("N ")]
    assert under, lines
    assert not any(l.startswith("S " + u + ":") for u in under for l in lines)


def test_run_qc_uploads_both_modules_and_the_algorithm_charges_config_micro_costs():
    import re
    from pathlib import Path
    from research_desk import config
    from research_desk.qc import run_qc
    src = (Path(run_qc.__file__).parent / "scalp_chain.py").read_text()
    assert sorted(run_qc.shared_imports(src)) == ["market_levels", "scalp_chain_stats"]
    m = re.search(r"^COSTS = (\{.*\})", src, re.M)
    assert m and eval(m.group(1)) == {s: config.MICRO_COST_BPS[s] for s in ("SPY", "QQQ")}
    # every price column the rules read is carried by the algorithm
    ks = re.search(r"^PRICE_KS = (sorted\(.*?\}\))$", src, re.M | re.S)
    have = eval(ks.group(1), {"DECS": (30, 60, 90, 270, 330), "N": 390})
    assert set(KS) <= set(have), set(KS) - set(have)


def test_gex_flagged_sessions_are_left_out_of_every_gex_rule_and_counted():
    df = _rows(390, seed=2, plant=40.0)
    df["gflag"] = 0
    base = S.analyze(df, COSTS)
    df["gflag"] = 1  # every session fails the gamma check: no GEX-conditioned rule has data
    lines = S.analyze(df, COSTS)
    assert any(l.startswith("GEX data-quality flag: 390 sessions") for l in lines), lines[:3]
    for rule in ("C2a", "C2b", "C3", "C4", "C5"):
        assert any(l.startswith(f"N {rule}") and "n=0 UNDERPOWERED" in l for l in lines), rule
        assert any(l.startswith(f"N {rule}") and "UNDERPOWERED" not in l for l in base), rule
    # rules that do not use GEX are untouched
    pick = lambda ls: [l for l in ls if l.startswith(("N C6", "N C7", "N C8"))]
    assert pick(lines) == pick(base)
