"""SPX settle validation algorithm: fixed window, fixed cut, and the trade arithmetic (no QC)."""
from __future__ import annotations

import inspect
from datetime import date

import pytest

from research_desk.qc import ev_spx_settle_val as v


def test_window_is_validation_only_and_the_cut_is_the_v1_median():
    assert (v.START, v.END) == (date(2025, 7, 1), date(2025, 12, 31))
    assert v.RANGE_CUT == 2.983
    src = inspect.getsource(v)
    assert "2024" not in src.split("EVENTS =")[0]  # no discovery dates outside the event list
    assert all(tok[:4] == "2025" and "20250701" <= tok[:8] <= "20251231" for tok in v.EVENTS.split(";"))


def test_ifly_strikes_on_the_spx_5_point_grid():
    ks = [float(k) for k in range(5800, 6201, 5)]
    assert v.ifly(ks, 6002.0) == [(-1, "C", 6000.0), (-1, "P", 6000.0), (1, "C", 6060.0), (1, "P", 5940.0)]
    assert v.ifly([5995.0, 6000.0, 6005.0], 6000.0) is None  # no wing 1% away


def test_tradeability_allows_spx_spreads_but_refuses_a_missing_or_wide_quote():
    assert v.leg_ok(9.80, 10.20)           # $0.40 <= max($0.50, $1.00)
    assert v.leg_ok(30.0, 32.5)            # $2.50 <= 10% of a $31.25 mid
    assert not v.leg_ok(0.0, 0.10)         # no bid
    assert not v.leg_ok(1.00, 1.80)        # $0.80 > max($0.50, $0.14)


def test_settled_pnl_and_risk_for_an_iron_fly():
    legs = [(-1, "C", 6000.0), (-1, "P", 6000.0), (1, "C", 6060.0), (1, "P", 5940.0)]
    q = {("C", 6000.0): (10.0, 10.2), ("P", 6000.0): (9.0, 9.2), ("C", 6060.0): (0.5, 0.6), ("P", 5940.0): (0.7, 0.8)}
    cr = v.credit(legs, q, 0.10)
    assert cr == pytest.approx((10.1 - 0.02) + (9.1 - 0.02) - (0.55 + 0.01) - (0.75 + 0.01) - 4 * 0.0065)
    assert v.max_risk(legs, cr) == pytest.approx(60 - cr)
    assert v.payoff(legs, 6010.0) == pytest.approx(-10.0)   # short call 10 in the money
    assert v.payoff(legs, 6100.0) == pytest.approx(-60.0)   # capped by the long wing


def test_stats_reports_worst_week_and_drawdown_per_1_lot():
    xs = [(date(2025, 7, 1), 0.1, 2.0, 20.0), (date(2025, 7, 2), -0.2, -4.0, 20.0),
          (date(2025, 7, 8), 0.05, 1.0, 20.0), (date(2025, 10, 6), 0.1, 2.0, 20.0)]
    c = v.stats(xs)
    assert c["worst_week"] == pytest.approx(-200.0)  # week of Jul 1: +200 - 400
    assert c["dd"] == pytest.approx(400.0)
    assert c["h2"] == pytest.approx(0.1) and c["n"] == 4


def test_dry_run_is_the_validation_code_with_only_window_header_and_output_changed():
    from pathlib import Path
    from research_desk.qc import make_spx_dryrun as mk
    qc = Path(v.__file__).parent
    assert (qc / "spx_settle_dryrun.py").read_text() == mk.build((qc / "ev_spx_settle_val.py").read_text())
    dry = (qc / "spx_settle_dryrun.py").read_text()
    out = dry[dry.index("def on_end_of_algorithm"):]
    assert "crs" not in out and "pay" not in out  # the dry run logs no returns


def test_full_session_accepts_an_index_close_after_16_and_refuses_a_half_day():
    # dry run 50533930664 skipped all 21 January days as early_close: QC's SPX session does not
    # close at exactly 16:00, and the check demanded 16:00 exactly
    from datetime import datetime
    d = date(2024, 1, 2)
    assert v.full_session(datetime(2024, 1, 2, 16, 0), d)
    assert v.full_session(datetime(2024, 1, 2, 16, 15), d)
    assert not v.full_session(datetime(2024, 1, 2, 13, 0), d)
    assert not v.full_session(datetime(2024, 1, 3, 16, 0), d)
