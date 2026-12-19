"""Index-level event calendar (event desk, 2026-12-18): catalysts/macro_calendar.csv.

One row per (date, event). time_et is when the news is public; a release at 08:30 ET is known
at that session's open, an FOMC statement at 14:00 ET is not.

Sources (public pages, generic User-Agent, fetched once and parsed):
  cpi, nfp  BLS archived news releases (bls.gov/bls/news-release/{cpi,empsit}.htm): the archive
            file names carry the release date (archives/cpi_MMDDYYYY.htm). 08:30 ET.
  pce       BEA "Personal Income and Outlays" release pages ("EMBARGOED UNTIL RELEASE AT 8:30").
            2023 (added 2026-12-19): BEA's 2023 news-release schedule, published Dec 2022
            (apps.bea.gov/scb/issues/2022/12-december/1222-news-releases-2023.htm); spot-checked
            against the July and December 2023 release pages.
  fomc      federalreserve.gov/monetarypolicy/fomccalendars.htm: the second day of each scheduled
            meeting (statement at 14:00 ET); sep = 1 for meetings with projections (marked *).
  opex      quarterly options expiration: third Friday of Mar/Jun/Sep/Dec (Thursday when that
            Friday is an exchange holiday). The S&P 500 quarterly rebalance takes effect after
            that day's close, so `opex` doubles as the S&P rebalance day.
  russell   Russell reconstitution: last Friday of June (effective after the close).
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Iterable, List

import pandas as pd

QUARTER_MONTHS = (3, 6, 9, 12)
EXCHANGE_HOLIDAY_FRIDAYS = {date(2026, 6, 19)}  # Juneteenth on the June 2026 third Friday


def third_friday(y: int, m: int) -> date:
    d = date(y, m, 15)
    return d + timedelta(days=(4 - d.weekday()) % 7)


def opex_days(years: Iterable[int]) -> List[date]:
    out = []
    for y in years:
        for m in QUARTER_MONTHS:
            d = third_friday(y, m)
            out.append(d - timedelta(days=1) if d in EXCHANGE_HOLIDAY_FRIDAYS else d)
    return out


def last_friday(y: int, m: int) -> date:
    d = (date(y, m + 1, 1) if m < 12 else date(y + 1, 1, 1)) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - 4) % 7)


def calendar(cpi: List[str], nfp: List[str], pce: List[str], fomc: List[tuple], years) -> pd.DataFrame:
    """fomc: (statement_date, sep 0/1)."""
    rows = [(d, "cpi", "08:30", 0) for d in cpi] + [(d, "nfp", "08:30", 0) for d in nfp]
    rows += [(d, "pce", "08:30", 0) for d in pce] + [(d, "fomc", "14:00", s) for d, s in fomc]
    rows += [(d.isoformat(), "opex", "16:00", 0) for d in opex_days(years)]
    rows += [(last_friday(y, 6).isoformat(), "russell", "16:00", 0) for y in years]
    out = pd.DataFrame(rows, columns=["date", "event", "time_et", "sep"])
    return out.drop_duplicates(["date", "event"]).sort_values(["date", "event"]).reset_index(drop=True)
