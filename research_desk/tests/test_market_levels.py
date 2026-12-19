"""Shared option-positioning and auction levels (event desk + intraday desk, 2026-12-19).
Definitions: reports/strategy_drafts/0DTE-preregistration.md, v2 "Shared definitions"."""
from __future__ import annotations

import math

import pytest

from research_desk import market_levels as lv

T1 = 1 / 252  # one trading day, in years


def C(k, oi, iv=0.15, t=T1, days=1, right="C"):
    return {"right": right, "strike": float(k), "t": t, "iv": iv, "oi": oi, "days": days}


def P(k, oi, iv=0.15, t=T1, days=1):
    return C(k, oi, iv, t, days, right="P")


def test_gamma_is_the_slope_of_delta():
    s, k, t, v, h = 500.0, 502.0, T1, 0.15, 0.01
    fd = (lv.bs_delta("C", s + h, k, t, v) - lv.bs_delta("C", s - h, k, t, v)) / (2 * h)
    assert lv.bs_gamma(s, k, t, v) == pytest.approx(fd, rel=1e-4)


def test_implied_vol_round_trip():
    p = lv.bs_price("P", 500.0, 495.0, T1, 0.22)
    assert lv.implied_vol(p, "P", 500.0, 495.0, T1) == pytest.approx(0.22, abs=1e-6)


def test_net_gex_counts_calls_plus_puts_minus_in_dollars_per_1pct():
    s = 500.0
    g = lv.bs_gamma(s, 500.0, T1, 0.15)
    assert lv.net_gex([C(500, 1000)], s) == pytest.approx(1000 * g * 100 * s * s * 0.01)
    assert lv.net_gex([P(500, 1000)], s) == pytest.approx(-1000 * g * 100 * s * s * 0.01)
    assert lv.gex_regime([C(500, 1000), P(500, 400)], s) == 1
    assert lv.gex_regime([C(500, 400), P(500, 1000)], s) == -1


def test_universe_keeps_expiries_within_7_days_and_strikes_within_5pct():
    chain = [C(500, 1, days=7), C(500, 1, days=8), P(476, 1), P(474, 1), C(525, 1), C(526, 1)]
    kept = lv.gex_universe(chain, 500.0)
    assert [(c["right"], c["strike"], c["days"]) for c in kept] == [("C", 500.0, 7), ("P", 476.0, 1), ("C", 525.0, 1)]


def test_gamma_flip_is_the_nearest_zero_crossing_and_none_without_one():
    # puts below spot, calls above: GEX is negative low, positive high, so it crosses between
    chain = [P(495, 5000), C(505, 5000)]
    f = lv.gamma_flip(chain, 500.0)
    assert f is not None and 495.0 < f < 505.0
    assert lv.net_gex(chain, f - 0.6) < 0 < lv.net_gex(chain, f + 0.6)
    assert lv.gamma_flip([C(500, 1000), C(505, 1000)], 500.0) is None


def test_gamma_flip_and_gex_are_pure_in_the_snapshot():
    chain = [P(495, 5000), C(505, 5000)]
    before = [dict(c) for c in chain]
    a, b = lv.net_gex(chain, 499.0), lv.net_gex(chain, 501.0)
    assert a != b and chain == before  # another spot, same snapshot, nothing recomputed in place


def test_max_oi_strike_and_walls():
    chain = [C(500, 100), P(500, 900), C(505, 800), C(510, 300), P(495, 700), P(490, 950)]
    assert lv.max_oi_strike(chain, 501.0) == 500.0   # 100 + 900 call+put OI
    assert lv.walls(chain, 501.0) == (505.0, 490.0)  # largest call OI above, largest put OI below
    assert lv.walls([C(500, 1)], 501.0) == (None, None)


def test_value_area_poc_70pct_and_nodes():
    # prior close 1000 -> bin width 0.50 (0.05%); bins by typical price
    vols = {1000.25: 10, 1000.75: 30, 1001.25: 100, 1001.75: 20, 1002.25: 5, 1002.75: 25, 1003.25: 10}
    bars = [(p, p, p, v) for p, v in vols.items()]  # h = l = c = bin centre
    va = lv.value_area(bars, prior_close=1000.0)
    assert va["width"] == pytest.approx(0.5)
    assert va["poc"] == pytest.approx(1001.25)
    # POC 100 (50%), add 30 below (65%), then 20 above (75%) >= 70%: stop
    assert (va["val"], va["vah"]) == (pytest.approx(1000.5), pytest.approx(1002.0))
    assert va["hvn"] == [pytest.approx(1001.25), pytest.approx(1002.75)]
    assert va["lvn"] == [pytest.approx(1002.25)]


def test_value_area_bin_width_is_a_parameter():
    bars = [(100.0, 100.0, 100.0, 1), (100.3, 100.3, 100.3, 1)]
    assert lv.value_area(bars, prior_close=100.0, bin_pct=0.01)["width"] == pytest.approx(1.0)
    assert math.isclose(lv.value_area(bars, prior_close=100.0)["width"], 0.05)


def test_value_area_tie_adds_the_upper_bin():
    vols = {1000.25: 10, 1000.75: 20, 1001.25: 100, 1001.75: 20, 1002.25: 10}
    va = lv.value_area([(p, p, p, v) for p, v in vols.items()], prior_close=1000.0)
    # POC 100 of 160 (62.5%); 20 below ties 20 above -> upper first -> 120 (75%) >= 70%
    assert (va["val"], va["vah"]) == (pytest.approx(1001.0), pytest.approx(1002.0))


def test_gamma_quality_is_the_median_mismatch_over_the_contracts_nearest_spot():
    s = 500.0
    rows = []
    for k in (498.0, 499.0, 500.0, 501.0, 502.0):
        rows.append({"strike": k, "t": T1, "iv": 0.15, "qc_gamma": lv.bs_gamma(s, k, T1, 0.15)})
    rows[0]["qc_gamma"] *= 1.10  # one bad contract: the median ignores it
    assert lv.gamma_quality(rows, s, n=5) == pytest.approx(0.0, abs=1e-12)
    far = [{"strike": k, "t": T1, "iv": 0.15, "qc_gamma": 1.0} for k in (560.0, 561.0, 562.0)]  # outside the nearest n
    assert lv.gamma_quality(rows + far, s, n=5) == pytest.approx(0.0, abs=1e-12)
    for r in rows:
        r["qc_gamma"] *= 1.05
    assert lv.gamma_quality(rows, s, n=5) == pytest.approx(1 - 1 / 1.05)  # QC 5% high everywhere
    assert lv.gamma_quality([], s) is None
