"""Treasury coupon-auction results (event desk, 2026-12-22): TreasuryDirect, free.

Source: https://www.treasurydirect.gov/TA_WS/securities/search?format=json&type={Note,Bond}&startDate=..&endDate=..
Nominal coupons only (no TIPS, no FRN). One row per auction, with:
  btc           bid-to-cover ratio
  dealer_share  primary dealers' share of competitive par awarded (high = weak demand: dealers took
                what end investors did not)
  indirect_share indirect bidders' share (foreign / investor demand; high = strong)
and *_rel = value / mean of the previous TRAIL same-tenor auctions - 1 (shares: value - mean). Only
EARLIER auctions of the same original term count, so the comparison is known at the auction.

Timing: the competitive close is 13:00 ET (11:30 for some). Results post within minutes. The desk
enters at the 15:00 ET ZN settlement that day, at least two hours later. QC labels ZN minute bars one
hour early (qc_verdicts note, 2026-12-20), so that bar's QC label is 14:00.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Iterable, List

import pandas as pd

TRAIL = 6            # six prior same-tenor auctions: about half a year for monthly tenors
ENTRY_ET = (15, 0)   # ZN settlement time, ET
ZN_LABEL_OFFSET = timedelta(hours=1)


def table(raw: Iterable[dict]) -> pd.DataFrame:
    rows = []
    for x in raw:
        if not isinstance(x, dict) or x.get("securityType") not in ("Note", "Bond"):
            continue
        if x.get("tips") == "Yes" or x.get("floatingRate") == "Yes":
            continue
        d = (x.get("competitiveAuctionCloseDate") or "")[:10]
        if not d:
            continue
        pd_, ind, dr = (float(x.get(k) or 0) for k in ("primaryDealersCompetitiveParAwarded",
                                                         "indirectBiddersCompetitiveParAwarded",
                                                         "directBiddersCompetitiveParAwarded"))
        tot = pd_ + ind + dr
        rows.append({"cusip": x.get("cusip"), "date": pd.Timestamp(d), "term": x.get("originalSecurityTerm") or x.get("securityTerm"),
                     "close_et": x.get("closingTimeCompetitive") or "01:00 PM",
                     "btc": float(x.get("bidToCoverRatio") or "nan"), "high_yield": float(x.get("highYield") or "nan"),
                     "dealer_share": pd_ / tot if tot else float("nan"),
                     "indirect_share": ind / tot if tot else float("nan")})
    t = pd.DataFrame(rows).drop_duplicates(["cusip", "date"]).sort_values(["term", "date"]).reset_index(drop=True)
    g = t.groupby("term")
    prior = lambda col: g[col].transform(lambda s: s.shift(1).rolling(TRAIL, min_periods=TRAIL).mean())  # noqa: E731
    t["btc_rel"] = t["btc"] / prior("btc") - 1
    t["dealer_rel"] = t["dealer_share"] - prior("dealer_share")
    t["indirect_rel"] = t["indirect_share"] - prior("indirect_share")
    return t


def entry_et(d: date, close_et: str) -> datetime:
    """The 15:00 ET settlement on the auction day (the close is 13:00 or earlier)."""
    return datetime(d.year, d.month, d.day, *ENTRY_ET)


def qc_zn_label(t_et: datetime) -> datetime:
    return t_et - ZN_LABEL_OFFSET
