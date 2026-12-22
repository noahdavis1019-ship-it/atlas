"""CFTC Commitments of Traders (COT) positioning for the swing desk (head of desk, 2026-12-22).

Source: publicreporting.cftc.gov (Socrata, free, no key), futures-only reports:
- TFF, Traders in Financial Futures (dataset gpe5-46if): speculators = LEVERAGED FUNDS (ES, NQ, RTY, ZN, 6E);
- Disaggregated (dataset 72hh-3qpy): speculators = MANAGED MONEY (GC, CL).
Contract codes are stable across the 2022-02 renames (checked 2026-12-22: one series per code to 2026-12-16).

Timing: positions are as of Tuesday; the CFTC releases them Friday 15:30 ET, one business day later when a
federal holiday falls in the release week. A report is usable only from the open of the first session
after its release (usable_date), and the join is as-of on that date, so no row sees an unreleased report.

COT Index (Williams; published method): 100 x (net - min) / (max - min) of net speculator position over the
trailing WINDOW weeks, this week included; NaN until WINDOW weeks exist or when the range is zero.
cot_chg: the weekly change of net speculator position as a share of open interest (tweak input).
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Dict, Optional

import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

WINDOW = 156   # published: 3 years of weekly reports
BASE = "https://publicreporting.cftc.gov/resource/{ds}.json"
UA = "research-desk-bot"  # generic client name; no personal details in requests
# market -> (dataset, contract code, long field, short field, proxy ETF in the desk's proxy table or None)
MARKETS: Dict[str, tuple] = {
    "ES": ("gpe5-46if", "13874A", "lev_money_positions_long", "lev_money_positions_short", "SPY"),
    "NQ": ("gpe5-46if", "209742", "lev_money_positions_long", "lev_money_positions_short", "QQQ"),
    "RTY": ("gpe5-46if", "239742", "lev_money_positions_long", "lev_money_positions_short", "IWM"),
    "ZN": ("gpe5-46if", "043602", "lev_money_positions_long", "lev_money_positions_short", "TLT"),
    "6E": ("gpe5-46if", "099741", "lev_money_positions_long", "lev_money_positions_short", None),
    "GC": ("72hh-3qpy", "088691", "m_money_positions_long_all", "m_money_positions_short_all", "GLD"),
    "CL": ("72hh-3qpy", "067651", "m_money_positions_long_all", "m_money_positions_short_all", "USO"),
}


def cot_index(net: pd.Series, window: int = WINDOW) -> pd.Series:
    lo = net.rolling(window, min_periods=window).min()
    hi = net.rolling(window, min_periods=window).max()
    rng = hi - lo
    return (100.0 * (net - lo) / rng).where(rng > 0)


def usable_date(report: pd.Timestamp, sessions) -> pd.Timestamp:
    """First session after the release: Friday after the Tuesday report, plus one business day for each
    federal holiday from Wednesday to Friday of that week (the CFTC then releases on Monday)."""
    report = pd.Timestamp(report).normalize()
    hol = USFederalHolidayCalendar().holidays(report, report + pd.Timedelta(days=10))
    release = report + pd.Timedelta(days=3)
    delay = int(((hol > report) & (hol <= release)).sum())
    while delay:
        release += pd.Timedelta(days=1)
        if release.weekday() < 5 and release not in hol:
            delay -= 1
    sess = pd.DatetimeIndex(sessions)
    if len(sess) == 0 or release < sess[0]:   # the calendar cannot say which session comes next
        return pd.NaT
    after = sess[sess > release]
    return after[0] if len(after) else pd.NaT


def frame(rows: list, long_f: str, short_f: str) -> pd.DataFrame:
    d = pd.DataFrame(rows)
    out = pd.DataFrame({"report": pd.to_datetime(d["report_date_as_yyyy_mm_dd"]).dt.normalize(),
                        "long": pd.to_numeric(d[long_f]), "short": pd.to_numeric(d[short_f]),
                        "oi": pd.to_numeric(d["open_interest_all"])})
    out = out.drop_duplicates("report").sort_values("report").reset_index(drop=True)
    out["net"] = out["long"] - out["short"]
    out["cot_idx"] = cot_index(out["net"])
    out["cot_chg"] = (out["net"] / out["oi"]).diff()
    return out


def fetch(market: str, since: str = "2019-01-01") -> pd.DataFrame:  # network: not unit-tested
    ds, code, lf, sf, _ = MARKETS[market]
    q = urllib.parse.urlencode({"$where": f"cftc_contract_market_code='{code}' AND report_date_as_yyyy_mm_dd >= '{since}'",
                                "$order": "report_date_as_yyyy_mm_dd", "$limit": "5000"})
    req = urllib.request.Request(BASE.format(ds=ds) + "?" + q, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        rows = json.loads(r.read())
    return frame(rows, lf, sf).assign(market=market)


def build(sessions, since: str = "2019-01-01") -> pd.DataFrame:
    """All markets with the usable date. One failing market does not stop the others (rule 7)."""
    parts = []
    for m in MARKETS:
        try:
            parts.append(fetch(m, since))
        except Exception as ex:  # counted by the caller via the missing market
            print(f"cot: {m} failed: {ex}")
    if not parts:
        return pd.DataFrame()
    out = pd.concat(parts, ignore_index=True)
    out["usable"] = [usable_date(r, sessions) for r in out["report"]]
    out["symbol"] = out["market"].map(lambda m: MARKETS[m][4])
    return out


def join(rows: pd.DataFrame, rep: pd.DataFrame) -> pd.DataFrame:
    """As-of join: each row gets its symbol's latest report with usable <= row date (usable at that open)."""
    r = rep.dropna(subset=["symbol", "usable"]).sort_values("usable")
    left = rows.reset_index().sort_values("date")
    m = pd.merge_asof(left, r[["symbol", "usable", "cot_idx", "cot_chg"]], left_on="date", right_on="usable",
                      by="symbol", direction="backward")
    m = m.sort_values("index").set_index("index")
    m.index.name = None
    return rows.assign(pre_cot_idx=m["cot_idx"].to_numpy(), pre_cot_chg=m["cot_chg"].to_numpy())
