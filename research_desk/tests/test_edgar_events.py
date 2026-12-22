"""edgar_events: Form 4 open-market purchase flags, no network."""
import pandas as pd

from research_desk import edgar_events as ee


def _sub(rows):
    return pd.DataFrame(rows, columns=["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERTRADINGSYMBOL"])


def _tr(rows):
    return pd.DataFrame(rows, columns=["ACCESSION_NUMBER", "TRANS_CODE", "TRANS_SHARES",
                                       "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD"])


def _own(rows):
    return pd.DataFrame(rows, columns=["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP"])


def test_only_open_market_buys_on_form4_count():
    sub = _sub([["a1", "02-JAN-2024", "4", "abc"], ["a2", "02-JAN-2024", "4/A", "ABC"],
                ["a3", "02-JAN-2024", "4", "ABC"], ["a4", "02-JAN-2024", "4", "ABC"]])
    tr = _tr([["a1", "P", "100", "10", "A"],   # counts
              ["a2", "P", "100", "10", "A"],   # amendment: excluded
              ["a3", "S", "100", "10", "D"],   # sale: excluded
              ["a4", "M", "100", "0", "A"]])   # option exercise at no price: excluded
    own = _own([["a1", "1", "Officer"], ["a2", "2", "Director"], ["a3", "3", "Director"], ["a4", "4", "Officer"]])
    p = ee.purchases(sub, tr, own)
    assert list(p["accession"]) == ["a1"]
    assert p["symbol"].iloc[0] == "ABC" and p["value_usd"].iloc[0] == 1000.0


def test_cluster_counts_distinct_buyers_in_trailing_10_days_only():
    p = pd.DataFrame({
        "accession": ["x1", "x2", "x3", "x4"],
        "filed": pd.to_datetime(["2024-01-01", "2024-01-05", "2024-01-20", "2024-01-05"]),
        "symbol": ["ABC", "ABC", "ABC", "XYZ"],
        "owner": ["o1", "o2", "o3", "o9"],
        "officer": [1, 0, 0, 0], "director": [0, 1, 1, 1], "ten_pct": [0, 0, 0, 0],
        "value_usd": [100.0, 200.0, 300.0, 50.0]})
    f = ee.flags(p).set_index(["symbol", "filed"])
    assert f.loc[("ABC", pd.Timestamp("2024-01-01")), "cluster"] == 0
    assert f.loc[("ABC", pd.Timestamp("2024-01-05")), "n_buyers_10d"] == 2   # o1 four days earlier
    assert f.loc[("ABC", pd.Timestamp("2024-01-05")), "cluster"] == 1
    assert f.loc[("ABC", pd.Timestamp("2024-01-20")), "n_buyers_10d"] == 1   # o2 is 15 days back
    assert f.loc[("XYZ", pd.Timestamp("2024-01-05")), "cluster"] == 0        # other issuer not counted


def test_form_idx_parse_and_family_flags_keep_listed_party_and_originals():
    lines = [
        "SC 13D           ACME CORP                                    111         2024-01-02  edgar/data/111/a1.txt\n",
        "SC 13D           ACTIVIST FUND LP                             999         2024-01-02  edgar/data/999/a1.txt\n",
        "SC 13D/A         ACME CORP                                    111         2024-01-03  edgar/data/111/a2.txt\n",
        "NT 10-K          BETA INC                                     222         2024-03-01  edgar/data/222/b1.txt\n",
        "424B2            ACME CORP                                    111         2024-01-04  edgar/data/111/n1.txt\n",
    ]
    idx = ee.parse_form_idx(lines)
    assert len(idx) == 5 and idx["cik"].tolist()[0] == 111
    tick = {111: "ACME", 222: "BETA"}            # the fund (999) is not listed
    d = ee.index_flags(idx, tick, "sc13d")
    assert d[["symbol", "filed"]].values.tolist() == [["ACME", "2024-01-02"]]   # amendment excluded
    assert ee.index_flags(idx, tick, "nt")["symbol"].tolist() == ["BETA"]
    assert ee.index_flags(idx, tick, "offering").empty                        # 424B2 notes excluded


def test_items_flags_keep_tracked_items_on_original_8k_only():
    t = pd.Timestamp
    fl = {"ACME": [
        {"accepted": t("2024-02-01T21:05:00Z"), "form": "8-K", "items": "5.02,9.01"},
        {"accepted": t("2024-02-02T12:00:00Z"), "form": "8-K/A", "items": "5.02"},    # amendment
        {"accepted": t("2024-02-03T12:00:00Z"), "form": "8-K", "items": "2.02,9.01"}, # untracked
        {"accepted": t("2024-02-04T13:00:00Z"), "form": "8-K", "items": "1.01,8.01"}]}
    d = ee.items_flags(fl)
    assert len(d) == 2
    first = d.iloc[0]
    assert first["item_502"] == 1 and first["item_101"] == 0 and first["filed"] == "2024-02-01"
    assert d.iloc[1][["item_101", "item_801"]].tolist() == [1, 1]


def test_shortint_is_stamped_after_publication_never_at_settlement():
    si = pd.DataFrame({"symbol": ["ACME"], "settlementDate": ["2024-01-12"],   # Friday
                       "currentShortPositionQuantity": [1000], "averageDailyVolumeQuantity": [200],
                       "changePercent": [5.0]})
    d = ee.shortint_flags(si).iloc[0]
    # 8 business days after Fri 2024-01-12, skipping MLK day (Mon 01-15): Thu 2024-01-25, 23:00 ET
    assert d["accepted_utc"] == "2024-01-26T04:00:00Z"
    assert d["ev_dtc"] == 5.0


def test_event_seed_filter_on_family_is_known_at_evopen():
    """The events seeds filter on `family` (which filing it is), known when the filing is public."""
    from research_desk import tree
    node = {"id": "E-x", "filter": "family == 'nt'", "side": "short", "decision": "evopen", "hold": "d1"}
    tree.validate_spec(node, ["symbol", "date", "family", "ev_nt_10k", "out_evopen_d1"])
    bad = dict(node, filter="out_evopen_d1 > 0")
    try:
        tree.validate_spec(bad, ["symbol", "date", "family", "out_evopen_d1"])
        raise AssertionError("an outcome column must not be usable in a filter")
    except tree.TreeError:
        pass


def _guard_daily(base=50.0, jump_on=None, jump=1.0):
    import numpy as np
    dates = pd.bdate_range("2024-01-01", periods=200)
    p = np.full(len(dates), base)
    if jump_on is not None:
        p[dates >= pd.Timestamp(jump_on)] *= jump
    rows = [{"symbol": "AAA", "date": d, "o": p[i], "h": p[i] * 1.01, "l": p[i] * 0.99, "c": p[i], "v": 1e6}
            for i, d in enumerate(dates)]
    return pd.DataFrame(rows)


def _guard_flag():
    return pd.DataFrame({"symbol": ["AAA"], "accepted_utc": ["2024-06-04T12:00:00Z"], "family": ["offering"]})


def test_events_guard_keeps_a_clean_5_dollar_plus_name():
    from research_desk import catalyst_stage as C
    assert len(C.build_events_table(_guard_flag(), _guard_daily(), None)) == 1


def test_events_guard_drops_sub_5_dollar_prior_close():
    from research_desk import catalyst_stage as C
    dropped = {}
    t = C.build_events_table(_guard_flag(), _guard_daily(base=0.25), None, dropped=dropped)
    assert t.empty and dropped["below_price_min"] == 1


def test_events_guard_drops_a_3x_prior_close_jump():
    """A 1-for-25 reverse split shows up as a 25x jump in the unadjusted prior close."""
    from research_desk import catalyst_stage as C
    dropped = {}
    t = C.build_events_table(_guard_flag(), _guard_daily(jump_on="2024-05-31", jump=25.0), None, dropped=dropped)
    assert t.empty and dropped["prev_close_jump"] == 1


def test_events_guard_drops_rows_within_10_sessions_of_a_split():
    from research_desk import catalyst_stage as C
    near = pd.DataFrame({"symbol": ["AAA"], "date": ["2024-06-14"], "ratio": [1.0]})   # 8 sessions after entry
    far = pd.DataFrame({"symbol": ["AAA"], "date": ["2024-07-15"], "ratio": [1.0]})
    dropped = {}
    assert C.build_events_table(_guard_flag(), _guard_daily(), None, splits=near, dropped=dropped).empty
    assert dropped["near_split"] == 1
    assert len(C.build_events_table(_guard_flag(), _guard_daily(), None, splits=far)) == 1


def test_macro_calendar_opex_is_third_friday_and_moves_off_a_holiday():
    from datetime import date
    from research_desk import macro_calendar as mc
    assert mc.third_friday(2024, 3) == date(2024, 3, 15)
    assert mc.third_friday(2025, 6) == date(2025, 6, 20)
    assert date(2026, 6, 18) in mc.opex_days([2026])          # Juneteenth Friday -> Thursday
    assert mc.last_friday(2025, 6) == date(2025, 6, 27)       # Russell reconstitution
    cal = mc.calendar(["2024-01-11"], [], [], [("2024-01-31", 0)], [2024])
    assert cal.loc[cal["event"] == "fomc", "time_et"].item() == "14:00"


def test_scheduled_202_drops_the_earlier_filing_of_a_same_name_pair_under_50_days():
    # A pre-announcement 20 days before the scheduled report is off-cycle; the report itself
    # and the next quarter's (91 days later) are scheduled. Another name is untouched.
    f = pd.DataFrame({"symbol": ["AAA", "AAA", "AAA", "BBB"],
                      "date": pd.to_datetime(["2024-01-10", "2024-01-30", "2024-04-30", "2024-01-10"])})
    assert ee.scheduled_202(f).tolist() == [False, True, True, True]


# FINRA's published schedule (finra.org short-interest reporting dates, read 2026-12-22): settlement ->
# publication date. Publication = settlement + 7 business days; reports are due 6:00 p.m. ET two business
# days after settlement. Pairs chosen across New Year, Juneteenth and Christmas.
FINRA_PUBLISHED = [("2026-11-13", "2026-11-24"), ("2026-12-15", "2026-12-24"), ("2026-12-31", "2027-01-12"),
                   ("2027-06-15", "2027-06-25"), ("2027-12-15", "2027-12-27")]


def test_shortint_is_never_usable_before_finra_publishes_it():
    from pandas.tseries.holiday import USFederalHolidayCalendar
    from pandas.tseries.offsets import CustomBusinessDay
    bd = CustomBusinessDay(calendar=USFederalHolidayCalendar())
    si = pd.DataFrame({"symbol": [f"S{i}" for i in range(len(FINRA_PUBLISHED))],
                       "settlementDate": [s for s, _ in FINRA_PUBLISHED],
                       "currentShortPositionQuantity": 1.0, "averageDailyVolumeQuantity": 1.0, "changePercent": 0.0})
    out = ee.shortint_flags(si).set_index("ev_settlement")
    for sett, pub in FINRA_PUBLISHED:
        stamp = pd.Timestamp(out.loc[sett, "accepted_utc"]).tz_convert("America/New_York")
        pub_evening = pd.Timestamp(pub + " 18:00", tz="America/New_York")
        assert stamp >= pub_evening, (sett, stamp, pub)                      # never before FINRA publishes
        nxt = pd.Timestamp(pub) + bd                                            # the business day after
        assert stamp <= pd.Timestamp(f"{nxt:%Y-%m-%d} 23:00", tz="America/New_York"), (sett, stamp, pub)  # at most one day late
