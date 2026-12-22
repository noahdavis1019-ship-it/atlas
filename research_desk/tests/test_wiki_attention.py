"""Wikipedia pageview attention (event desk, 2026-12-22): day D's count (a UTC day) is usable only from
the next session's open, and abnormal attention at a session uses only days before it."""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from research_desk import wiki_attention as wa

SESS = [d for d in pd.bdate_range("2024-03-01", "2024-04-30").date if d != date(2024, 3, 29)]  # Good Friday


def test_day_d_is_usable_from_the_next_session_open_never_the_same_day():
    assert wa.usable_session(date(2024, 3, 27), SESS) == date(2024, 3, 28)   # a session day -> the next one
    assert wa.usable_session(date(2024, 3, 28), SESS) == date(2024, 4, 1)    # Thursday before Good Friday
    assert wa.usable_session(date(2024, 3, 30), SESS) == date(2024, 4, 1)    # a weekend day


def test_abnormal_attention_uses_the_7_days_before_the_session_against_8_prior_weeks():
    days = pd.date_range("2024-01-01", "2024-04-30").date
    views = pd.Series(100.0, index=days)
    s = date(2024, 4, 8)
    views[s - timedelta(days=1)] = 100.0 + 7 * 100.0       # the day before s: inside the 7-day window
    views[s] = 1e9                                          # day s itself must not count
    aa = wa.abnormal(views, s)
    assert np.isclose(aa, np.log(1400.0) - np.log(700.0))
    assert np.isnan(wa.abnormal(views.loc[:date(2024, 2, 20)], date(2024, 2, 20)))  # < 8 prior weeks


def test_a_series_with_dead_weeks_is_flagged_as_unusable():
    days = pd.date_range("2024-01-01", "2024-04-30").date
    v = pd.Series(100.0, index=days)
    v[date(2024, 2, 1):date(2024, 2, 20)] = 0.0             # e.g. views under an old title before a rename
    assert wa.dead_weeks(v) >= 2


def test_a_day_the_api_omits_counts_as_zero_views_not_as_missing():
    raw = {date(2024, 1, 1): 5.0, date(2024, 1, 3): 7.0}   # the API returns no row for a 0-view day
    s = wa.as_series(raw, date(2024, 1, 1), date(2024, 1, 4))
    assert list(s.index) == [date(2024, 1, 1), date(2024, 1, 2), date(2024, 1, 3), date(2024, 1, 4)]
    assert list(s.values) == [5.0, 0.0, 7.0, 0.0]


def test_decision_sessions_are_10_apart_and_every_hold_ends_inside_the_window():
    sess = list(pd.bdate_range("2024-01-02", "2024-06-28").date)[:70]  # 70: a hold from session 60 would end at 70, outside
    ds = wa.decision_sessions(sess, hold=10)
    pos = [sess.index(d) for d in ds]
    assert pos[0] == 0
    assert all(b - a == 10 for a, b in zip(pos, pos[1:]))               # holds never overlap
    assert pos[-1] + 10 <= len(sess) - 1                                # the last hold still ends in-window
    assert pos[-1] + 20 > len(sess) - 1                                 # and no decision is dropped early
