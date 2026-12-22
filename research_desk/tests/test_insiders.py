"""Insider open-market purchases (insiders.py): Cohen-Malloy-Pomorski routine vs opportunistic. No network."""
import numpy as np
import pandas as pd

from research_desk import insiders


def _t(owner, sym, trans, filed, code="P", value=50_000.0, title=""):
    return {"owner": owner, "symbol": sym, "trans_date": pd.Timestamp(trans), "filed": pd.Timestamp(filed),
            "code": code, "value_usd": value, "title": title}


def test_usable_from_the_session_after_the_filing_date_not_the_trade_date():
    # One reason to fail: the signal date is derived from the transaction date (2024-03-01) instead of the
    # filing date (Tue 2024-03-12): usable must be the first session after the filing, Wed 2024-03-13.
    sess = pd.bdate_range("2024-02-26", "2024-03-29")
    rows = pd.DataFrame([_t("A", "XYZ", "2024-03-01", "2024-03-12")])
    out = insiders.add_usable(rows, sess)
    assert out["usable"].iloc[0] == pd.Timestamp("2024-03-13")


def test_routine_vs_opportunistic_uses_only_prior_years_and_prior_filings():
    # One reason to fail: CMP classification is wrong: routine = traded in the same calendar month in each
    # of the 3 prior years; opportunistic = traded in each of those years but not routine; otherwise
    # unclassified. Trades filed after the buy's filing date must not count.
    rows = [
        _t("R", "XYZ", "2021-03-10", "2021-03-11", "S"), _t("R", "XYZ", "2022-03-09", "2022-03-10", "P"),
        _t("R", "XYZ", "2023-03-08", "2023-03-09", "S"), _t("R", "XYZ", "2024-03-12", "2024-03-13"),
        _t("O", "XYZ", "2021-01-05", "2021-01-06", "S"), _t("O", "XYZ", "2022-06-01", "2022-06-02", "P"),
        _t("O", "XYZ", "2023-10-02", "2023-10-03", "S"), _t("O", "XYZ", "2024-03-12", "2024-03-13"),
        _t("U", "XYZ", "2022-03-01", "2022-03-02", "S"), _t("U", "XYZ", "2023-03-01", "2023-03-02", "S"),
        _t("U", "XYZ", "2024-03-12", "2024-03-13"),
        # L's 2021 trade was only filed in 2024-04, after the buy: it must not make L classifiable
        _t("L", "XYZ", "2021-02-01", "2024-04-01", "S"), _t("L", "XYZ", "2022-02-01", "2022-02-02", "S"),
        _t("L", "XYZ", "2023-02-01", "2023-02-02", "S"), _t("L", "XYZ", "2024-03-12", "2024-03-13"),
    ]
    out = insiders.classify(pd.DataFrame(rows))
    b = out[(out["code"] == "P") & (out["trans_date"] == pd.Timestamp("2024-03-12"))].set_index("owner")
    assert b.loc["R", "cmp"] == "routine"
    assert b.loc["O", "cmp"] == "opportunistic"
    assert b.loc["U", "cmp"] == "unclassified"
    assert b.loc["L", "cmp"] == "unclassified"


def test_events_flag_clusters_and_ceo_cfo_size():
    # One reason to fail: cluster is not >= 2 distinct insiders with buys filed in the 30 days ending at the
    # filing, or the CEO/CFO flag is not a CEO/CFO title with >= $100k bought that filing day.
    rows = pd.DataFrame([
        _t("A", "XYZ", "2024-05-01", "2024-05-02", title="Chief Executive Officer", value=150_000),
        _t("B", "XYZ", "2024-05-20", "2024-05-21", title="Director", value=20_000),
        _t("C", "XYZ", "2024-07-10", "2024-07-11", title="CFO", value=90_000),
    ])
    rows["cmp"] = "opportunistic"
    ev = insiders.events(rows).set_index("filed")
    assert ev.loc[pd.Timestamp("2024-05-02"), "ceo_cfo_100k"] == 1 and ev.loc[pd.Timestamp("2024-05-02"), "cluster"] == 0
    assert ev.loc[pd.Timestamp("2024-05-21"), "cluster"] == 1   # A within 30 days before
    assert ev.loc[pd.Timestamp("2024-07-11"), "cluster"] == 0 and ev.loc[pd.Timestamp("2024-07-11"), "ceo_cfo_100k"] == 0


def test_cluster_needs_separate_filings_not_joint_owners_of_one_filing():
    # One reason to fail: two owners on ONE filing (e.g. a fund and its manager filing jointly) count as a
    # cluster; cluster_sep needs >= 2 different owners on >= 2 separate filings in the 30 days.
    rows = pd.DataFrame([_t("F", "XYZ", "2024-05-01", "2024-05-02"), _t("M", "XYZ", "2024-05-01", "2024-05-02"),
                         _t("F", "ABC", "2024-05-01", "2024-05-02"), _t("G", "ABC", "2024-05-03", "2024-05-06")])
    rows["accession"] = ["acc1", "acc1", "acc2", "acc3"]
    rows["cmp"] = "unclassified"
    ev = insiders.events(rows).set_index(["symbol", "filed"])
    assert ev.loc[("XYZ", pd.Timestamp("2024-05-02")), "cluster"] == 1        # distinct owners, one filing
    assert ev.loc[("XYZ", pd.Timestamp("2024-05-02")), "cluster_sep"] == 0
    assert ev.loc[("ABC", pd.Timestamp("2024-05-06")), "cluster_sep"] == 1    # two filings, two owners


def test_filing_before_the_session_calendar_is_unknown_not_the_first_session():
    # One reason to fail: a filing dated before the calendar starts is mapped onto the calendar's first
    # session (a stale entry weeks or years late) instead of NaT.
    sess = pd.bdate_range("2024-01-02", "2024-03-29")
    rows = pd.DataFrame([_t("A", "XYZ", "2023-11-30", "2023-12-05"), _t("B", "XYZ", "2024-01-02", "2024-01-02")])
    out = insiders.add_usable(rows, sess)
    assert pd.isna(out["usable"].iloc[0])
    assert out["usable"].iloc[1] == pd.Timestamp("2024-01-03")
