"""Point-in-time 'earnings date announced' table (event desk, 2026-12-20, for the swing desk's PREK)."""
from __future__ import annotations

from datetime import date

from research_desk import earnings_announce as ea


def test_sessions_skip_weekends_and_nyse_holidays():
    s = ea.sessions(date(2024, 11, 25), date(2024, 12, 3))
    assert date(2024, 11, 28) not in s          # Thanksgiving
    assert date(2024, 11, 30) not in s          # Saturday
    assert s[0] == date(2024, 11, 25) and s[-1] == date(2024, 12, 3) and len(s) == 6


def test_lead_counts_sessions_after_the_announcement_up_to_the_report():
    s = ea.sessions(date(2024, 1, 1), date(2024, 3, 1))
    # announced Mon 2024-01-08, report Thu 2024-01-18: sessions 9,10,11,12,16,17,18 (MLK 15th) = 7
    assert ea.lead_sessions(date(2024, 1, 8), date(2024, 1, 18), s) == 7
    assert ea.lead_sessions(date(2024, 1, 18), date(2024, 1, 18), s) == 0


def test_dates_are_read_only_near_earnings_words():
    txt = ("Acme will report fourth quarter results on Thursday, February 1, 2024, after the market "
           "closes. For the quarter ended December 31, 2023 revenue grew.")
    got = ea.announced_dates(txt, date(2024, 1, 10))
    assert date(2024, 2, 1) in got
    plain = "The lease expires on March 3, 2025 and the warehouse moves."
    assert ea.announced_dates(plain, date(2024, 1, 10)) == set()


def test_a_date_without_a_year_takes_the_next_occurrence_after_the_filing():
    txt = "The company will host a conference call on January 25 to discuss results."
    assert ea.announced_dates(txt, date(2023, 12, 20)) == {date(2024, 1, 25)}


def test_match_takes_the_earliest_filing_before_the_report_that_names_it():
    reports = [date(2024, 2, 1)]
    filings = [(date(2024, 2, 1), {date(2024, 2, 1)}),      # the release itself: not an announcement
               (date(2024, 1, 10), {date(2024, 2, 1)}),
               (date(2023, 12, 1), {date(2024, 2, 1)}),
               (date(2024, 1, 5), {date(2024, 3, 9)})]       # names another date
    assert ea.match(reports, filings) == {date(2024, 2, 1): date(2023, 12, 1)}
    assert ea.match(reports, [(date(2024, 1, 31), {date(2024, 2, 2)})]) == {date(2024, 2, 1): date(2024, 1, 31)}  # call next day
    assert ea.match(reports, [(date(2024, 1, 31), {date(2024, 2, 5)})]) == {}


def test_predicted_date_is_the_same_quarter_a_year_earlier_plus_364_days():
    hist = [date(2023, 2, 2), date(2023, 5, 4), date(2023, 8, 3), date(2023, 11, 2), date(2024, 2, 1)]
    assert ea.predicted(date(2024, 2, 1), hist) == date(2024, 2, 1)      # 2023-02-02 + 364
    assert ea.predicted(date(2023, 5, 4), hist) is None                   # no report a year before


def test_the_earnings_release_itself_is_not_an_announcement():
    assert ea.match([date(2024, 2, 1)], [(date(2024, 2, 1), {date(2024, 2, 1)})]) == {}
