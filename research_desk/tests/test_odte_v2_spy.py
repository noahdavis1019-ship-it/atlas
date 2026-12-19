"""0DTE v2 SPY cells (RS-P, RS-W, RS-V, RS-I, BO-G, BO-V): strike rules and eligibility, no QC."""
from __future__ import annotations

from datetime import date

import pytest

from research_desk.qc import odte_v2_spy as s

KS = [float(k) for k in range(470, 531)]


def test_in_band_is_half_to_two_implied_moves():
    assert s.in_band(2.0, 4.0) and s.in_band(8.0, 4.0)
    assert not s.in_band(1.9, 4.0) and not s.in_band(8.1, 4.0)


def test_pin_fly_centres_on_the_max_oi_strike_only_when_it_is_near():
    # spot 500.3, IM 4: pin 502 is 1.7 away (<= 0.5 x IM = 2.0): fly at 502, wings ~1% of spot (5)
    assert s.pin_fly(KS, 500.3, 502.0, 4.0) == [(-1, "C", 502.0), (-1, "P", 502.0), (1, "C", 507.0), (1, "P", 497.0)]
    assert s.pin_fly(KS, 500.3, 503.0, 4.0) is None  # 2.7 away > 2.0
    assert s.pin_fly(KS, 500.3, None, 4.0) is None


def test_condor_wings_sit_06pct_beyond_each_short():
    assert s.condor(KS, 500.0, 506.0, 494.0) == [(-1, "C", 506.0), (-1, "P", 494.0), (1, "C", 509.0), (1, "P", 491.0)]
    assert s.condor(KS, 500.0, 494.0, 506.0) is None          # shorts on the wrong sides
    assert s.condor([494.0, 500.0, 506.0], 500.0, 506.0, 494.0) is None  # no wings in the chain


def test_ic1_shorts_at_one_implied_move():
    assert s.ic1(KS, 500.2, 4.0)[:2] == [(-1, "C", 504.0), (-1, "P", 496.0)]


def test_wall_condor_needs_both_walls_in_band():
    assert s.wall_condor(KS, 500.0, 4.0, (506.0, 494.0)) is not None     # 6 away, IM 4: in [2, 8]
    assert s.wall_condor(KS, 500.0, 4.0, (501.0, 494.0)) is None         # call wall 1 away: too close
    assert s.wall_condor(KS, 500.0, 4.0, (None, 494.0)) is None


def test_value_area_condor_needs_spot_inside_value_and_edges_in_band():
    # VAH 505.3 -> short call 506 (first strike at or above), VAL 494.6 -> short put 494
    legs = s.va_condor(KS, 500.0, 4.0, 505.3, 494.6)
    assert legs[:2] == [(-1, "C", 506.0), (-1, "P", 494.0)]
    assert s.va_condor(KS, 506.0, 4.0, 505.3, 494.6) is None   # spot outside value
    assert s.va_condor(KS, 500.0, 4.0, 501.0, 494.6) is None   # VAH 1 away: too close


def test_straddle_and_value_breakout_spread():
    assert s.straddle(KS, 500.4) == [(1, "C", 500.0), (1, "P", 500.0)]
    assert s.debit_spread(KS, 500.4, 4.0, +1) == [(1, "C", 500.0), (-1, "C", 504.0)]
    assert s.debit_spread(KS, 500.4, 4.0, -1) == [(1, "P", 500.0), (-1, "P", 496.0)]
    assert s.value_direction(506.0, 505.3, 494.6) == 1
    assert s.value_direction(494.0, 505.3, 494.6) == -1
    assert s.value_direction(500.0, 505.3, 494.6) == 0


def test_rv20_needs_20_prior_sessions_and_takes_the_median():
    hist = [float(i) for i in range(1, 25)]  # 24 sessions
    assert s.rv20(hist[:19]) is None
    assert s.rv20(hist) == pytest.approx(14.5)  # median of 5..24


def test_cells_keep_controls_to_the_test_days():
    d1, d2, d3 = date(2024, 1, 2), date(2024, 1, 3), date(2024, 1, 4)
    test = [{"d": d1}, {"d": d3}]
    ctrl = [{"d": d1}, {"d": d2}, {"d": d3}]
    assert [r["d"] for r in s.same_days(ctrl, test)] == [d1, d3]


def test_short_summary_and_quantile():
    assert s.short({"n": 2}) == "na"
    assert s.short({"n": 90, "mean": 0.021, "t": 1.234}) == "+2.1%/t=1.23"
    assert s.quantile([float(i) for i in range(101)], 0.67) == 67.0
