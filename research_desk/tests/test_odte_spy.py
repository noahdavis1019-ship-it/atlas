"""SPY 0DTE measurement algorithm: the pure pieces the QC run depends on (no QC, no network)."""
from __future__ import annotations

from datetime import date

import pytest

from research_desk.qc import odte_spy as o


def test_fill_price_moves_against_us_by_f_of_the_spread():
    assert o.px(1.00, 1.10, 1, 0.10) == pytest.approx(1.06)   # buy: mid 1.05 + 0.01
    assert o.px(1.00, 1.10, -1, 0.10) == pytest.approx(1.04)  # sell: mid 1.05 - 0.01


def test_iron_fly_credit_and_max_risk_at_each_fill():
    legs = [(-1, "C", 500.0), (-1, "P", 500.0), (1, "C", 505.0), (1, "P", 495.0)]
    q = {("C", 500.0): (1.90, 2.00), ("P", 500.0): (1.80, 1.90), ("C", 505.0): (0.10, 0.12), ("P", 495.0): (0.20, 0.22)}
    assert o.open_credit(legs, q, 0.0) == pytest.approx(1.95 + 1.85 - 0.11 - 0.21)
    assert o.open_credit(legs, q, 0.25) == pytest.approx(3.48 - 2 * 0.025 - 2 * 0.005)
    c = o.open_credit(legs, q, 0.0)
    assert o.max_risk(legs, c) == pytest.approx(5 - c)  # wing width less the credit


def test_bwb_max_risk_is_the_wing_difference_less_the_credit():
    legs = [(1, "P", 492.0), (-2, "P", 490.0), (1, "P", 486.0)]
    assert o.max_risk(legs, 0.30) == pytest.approx((4 - 2) - 0.30)


def test_close_cash_is_what_buying_back_costs():
    legs = [(-1, "C", 500.0), (1, "C", 503.0)]
    q = {("C", 500.0): (0.50, 0.60), ("C", 503.0): (0.05, 0.07)}
    # buy back the short at 0.55 + 0.01, sell the long at 0.06 - 0.002
    assert o.close_cash(legs, q, 0.10) == pytest.approx(-0.56 + 0.058)
    assert o.mid_cost(legs, q) == pytest.approx(0.55 - 0.06)


def test_nearest_breaks_a_tie_away_from_spot():
    assert o.nearest([499.0, 500.0, 501.0, 502.0], 500.5, 500.0) == 501.0
    assert o.nearest([497.0, 498.0, 499.0], 497.5, 500.0) == 497.0


def test_structures_use_the_preregistered_strikes():
    ks = [float(k) for k in range(480, 521)]
    assert o.structure("IFLY", ks, 500.2, 3.0) == [(-1, "C", 500.0), (-1, "P", 500.0), (1, "C", 505.0), (1, "P", 495.0)]
    assert o.structure("IC1", ks, 500.2, 3.0) == [(-1, "C", 503.0), (-1, "P", 497.0), (1, "C", 506.0), (1, "P", 494.0)]
    assert o.structure("BWB", ks, 500.2, 3.0) == [(1, "P", 501.0), (-2, "P", 499.0), (1, "P", 495.0)]
    assert o.structure("IFLY", [498.0, 499.0, 500.0, 501.0, 502.0], 500.0, 3.0) is None  # no $5 wing


def test_icd_takes_the_strikes_nearest_015_delta():
    ks = [float(k) for k in range(480, 521)]
    deltas = {("C", 503.0): 0.25, ("C", 504.0): 0.16, ("C", 505.0): 0.09,
              ("P", 497.0): -0.24, ("P", 496.0): -0.13, ("P", 495.0): -0.08}
    assert o.structure("ICD", ks, 500.0, 3.0, deltas) == [(-1, "C", 504.0), (-1, "P", 496.0),
                                                         (1, "C", 507.0), (1, "P", 493.0)]


def test_implied_vol_recovers_the_vol_and_delta_is_signed():
    t = 120 / (252 * 390)
    p = o.bs_price("C", 500.0, 503.0, t, 0.18)
    assert o.implied_vol(p, "C", 500.0, 503.0, t) == pytest.approx(0.18, abs=1e-6)
    assert 0 < o.bs_delta("C", 500.0, 503.0, t, 0.18) < 0.5
    assert -0.5 < o.bs_delta("P", 500.0, 497.0, t, 0.18) < 0
    assert o.implied_vol(2.0, "C", 505.0, 503.0, t) is None  # at intrinsic: no vol


def test_ps_trigger_takes_half_the_credit_or_stops_at_twice():
    assert o.trigger(0.50, 1.00) == "TP"
    assert o.trigger(0.51, 1.00) is None
    assert o.trigger(2.00, 1.00) == "SL"
    assert o.trigger(1.99, 1.00) is None


def test_cell_clusters_by_week_and_measures_drawdown_in_dollars():
    xs = [(date(2024, 1, 2), 0.10, 0.20, 2.0), (date(2024, 1, 3), -0.30, -0.60, 2.0),
          (date(2024, 1, 9), 0.20, 0.40, 2.0), (date(2024, 1, 16), 0.05, 0.10, 2.0)]
    c = o.cell(xs)
    assert c["n"] == 4 and c["weeks"] == 3
    assert c["dd"] == pytest.approx(60.0)        # +$20 then -$60 per 1-lot
    assert c["dd_risk"] == pytest.approx(60 / 200)
    assert c["pnl"] == pytest.approx(10.0)
