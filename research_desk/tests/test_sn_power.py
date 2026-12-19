"""Single-name power check: strike helpers identical to the SPY v2 algorithm; earnings weeks; legs."""
from __future__ import annotations

import inspect
from datetime import date

from research_desk.qc import odte_v2_spy as spy, sn_power as sn


def test_strike_helpers_are_the_spy_v2_code_verbatim():
    for n in ("in_band", "_wing", "fly_at", "pin_fly", "condor", "wall_condor"):
        assert inspect.getsource(getattr(sn, n)) == inspect.getsource(getattr(spy, n)), n
    for c in ("WING_PCT", "IC_WING_PCT", "WING_TOL", "PIN_MAX_IM", "BAND_LO", "BAND_HI"):
        assert getattr(sn, c) == getattr(spy, c), c


def test_earnings_weeks_skip_the_thursday_of_a_scheduled_report():
    wk = sn.skip_weeks(sn.SKIP_WEEKS)
    assert date(2024, 10, 31) in wk["AAPL"]   # AAPL reported Thu 2024-10-31 after the close
    assert date(2024, 11, 7) not in wk["AAPL"]
    assert set(wk) == set(sn.NAMES)


def test_single_name_leg_rule():
    assert sn.leg_ok(1.00, 1.08)          # $0.08 <= 10% of 1.04
    assert sn.leg_ok(0.10, 0.15)          # $0.05 floor
    assert not sn.leg_ok(1.00, 1.20)      # $0.20 > max($0.05, $0.11)
    assert not sn.leg_ok(0.0, 0.05)
