"""CFTC Commitments of Traders loader (cot.py). No network: fetch is never called here."""
import numpy as np
import pandas as pd
import pytest

from research_desk import cot


def test_cot_index_is_min_max_position_of_net_over_the_trailing_window_including_this_week():
    # One reason to fail: the index is not 100 * (net - min) / (max - min) over the last WINDOW weeks
    # (this week included), NaN until WINDOW weeks exist.
    net = pd.Series([0.0, 10.0, 5.0, 20.0, 15.0])
    idx = cot.cot_index(net, window=3).tolist()
    assert np.isnan(idx[0]) and np.isnan(idx[1])
    assert idx[2] == pytest.approx(50.0)      # window [0, 10, 5]
    assert idx[3] == pytest.approx(100.0)     # window [10, 5, 20]
    assert idx[4] == pytest.approx(200 / 3)   # window [5, 20, 15]: (15 - 5) / 15
    flat = cot.cot_index(pd.Series([3.0, 3.0, 3.0]), window=3).tolist()
    assert np.isnan(flat[2])                   # no range: undefined, not 0 or 50


def test_signal_is_usable_only_from_the_session_after_the_friday_release():
    # One reason to fail: a Tuesday report is usable before the open of the first session after its
    # Friday 15:30 ET release (or after the delayed release in a holiday week).
    sess = pd.bdate_range("2024-11-01", "2024-12-31")
    sess = sess[~sess.isin(pd.to_datetime(["2024-11-28", "2024-12-25"]))]
    # normal week: report Tue 2024-11-12, release Fri 11-15, usable Mon 11-18
    assert cot.usable_date(pd.Timestamp("2024-11-12"), sess) == pd.Timestamp("2024-11-18")
    # Thanksgiving (Thu 11-28): release moves to Mon 12-02, usable Tue 12-03
    assert cot.usable_date(pd.Timestamp("2024-11-26"), sess) == pd.Timestamp("2024-12-03")
    # Christmas (Wed 12-25): release moves to Mon 12-30, usable Tue 12-31
    assert cot.usable_date(pd.Timestamp("2024-12-24"), sess) == pd.Timestamp("2024-12-31")


def test_join_uses_only_reports_usable_by_the_row_date():
    # One reason to fail: a row picks up a report that was not yet usable at its open, or another market's.
    rep = pd.DataFrame({"symbol": ["SPY", "SPY", "GLD"],
                        "usable": pd.to_datetime(["2024-11-18", "2024-11-25", "2024-11-18"]),
                        "cot_idx": [95.0, 5.0, 50.0], "cot_chg": [0.01, -0.02, 0.0]})
    rows = pd.DataFrame({"symbol": ["SPY", "SPY", "SPY", "GLD", "QQQ"],
                         "date": pd.to_datetime(["2024-11-15", "2024-11-18", "2024-11-22", "2024-11-25", "2024-11-25"])})
    out = cot.join(rows, rep)
    assert np.isnan(out["pre_cot_idx"].iloc[0])          # before the first report is usable
    assert out["pre_cot_idx"].iloc[1] == 95.0            # usable at that open
    assert out["pre_cot_idx"].iloc[2] == 95.0            # the 11-25 report is not usable yet on 11-22
    assert out["pre_cot_idx"].iloc[3] == 50.0            # GLD's own report, not SPY's
    assert np.isnan(out["pre_cot_idx"].iloc[4])          # QQQ has no report


def test_release_before_the_calendar_is_unknown_not_the_first_session():
    # One reason to fail: a release dated before the session calendar starts maps onto its first session.
    sess = pd.bdate_range("2024-12-02", "2024-12-31")
    assert pd.isna(cot.usable_date(pd.Timestamp("2024-11-12"), sess))
    assert cot.usable_date(pd.Timestamp("2024-12-03"), sess) == pd.Timestamp("2024-12-09")
