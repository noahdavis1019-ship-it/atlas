"""Treasury auction results (TreasuryDirect) for the event desk: no look-ahead in the trailing
comparisons, and the ZN entry bar after the 13:00 ET results with QC's one-hour ZN label offset."""
from __future__ import annotations

from datetime import date, datetime

import pandas as pd

from research_desk import treasury_results as tr


def _rows(term, dates, btc, dealer, indirect, total=100.0):
    return [{"cusip": f"{term}{i}", "competitiveAuctionCloseDate": f"{d}T00:00:00", "securityType": "Note",
             "originalSecurityTerm": term, "securityTerm": term, "tips": "No", "floatingRate": "No",
             "closingTimeCompetitive": "01:00 PM", "bidToCoverRatio": str(b),
             "primaryDealersCompetitiveParAwarded": str(dl), "indirectBiddersCompetitiveParAwarded": str(ind),
             "directBiddersCompetitiveParAwarded": str(total - dl - ind), "highYield": "4.0"}
            for i, (d, b, dl, ind) in enumerate(zip(dates, btc, dealer, indirect))]


def test_trailing_comparison_uses_only_earlier_auctions_of_the_same_tenor():
    dates = [f"2024-0{m}-10" for m in range(1, 9)]  # 8 monthly 10-year auctions
    raw = _rows("10-Year", dates, [2.0] * 7 + [3.0], [20.0] * 8, [60.0] * 8)
    raw += _rows("1-Year", dates, [9.0] * 8, [50.0] * 8, [10.0] * 8)  # sorts before "10-Year": must not leak in
    t = tr.table(raw).set_index(["term", "date"])
    last = t.loc[("10-Year", pd.Timestamp("2024-08-10"))]
    assert abs(last["btc_rel"] - 0.5) < 1e-12           # 3.0 vs the mean of the 6 prior (2.0)
    first7 = t.loc[("10-Year", pd.Timestamp("2024-07-10"))]
    assert abs(first7["btc_rel"]) < 1e-12               # the 7th auction: its own value does not count
    assert pd.isna(t.loc[("10-Year", pd.Timestamp("2024-06-10")), "btc_rel"])  # fewer than 6 prior


def test_shares_are_of_competitive_par_awarded():
    raw = _rows("10-Year", ["2024-01-10"], [2.5], [20.0], [65.0])
    row = tr.table(raw).iloc[0]
    assert abs(row["dealer_share"] - 0.20) < 1e-12 and abs(row["indirect_share"] - 0.65) < 1e-12


def test_entry_is_the_1500_et_settle_after_the_1300_results_at_qc_label_1400():
    t = tr.entry_et(date(2024, 1, 10), "01:00 PM")
    assert t == datetime(2024, 1, 10, 15, 0)
    assert tr.qc_zn_label(t) == datetime(2024, 1, 10, 14, 0)   # QC labels ZN bars one hour early
    assert (t - datetime(2024, 1, 10, 13, 0)).total_seconds() >= 3600  # results public well before entry
