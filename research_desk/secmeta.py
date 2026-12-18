"""SEC company metadata for the swing desk: sector (from the SIC code) and shares outstanding.

Head of desk (2026-12-18): "a sector column from SEC SIC codes (earnings.py already fetches
the submissions JSON: read sic there, map to the 11 SPDR sectors); a float/shares-outstanding
column if the SEC company facts API has it (dei:EntityCommonStockSharesOutstanding)".

Sector: the SIC code (submissions JSON, top-level "sic") mapped to a SPDR sector ETF ticker.
SIC is a 1987 industry code, not GICS, so the map is approximate: the largest known misfit is
internet media (GOOGL, META: SIC 7370) landing in XLK where GICS puts them in XLC. The sector
ETF is also what the laggard family measures a name against, so the map returns the ETF.

Shares: dei:EntityCommonStockSharesOutstanding from each 10-K/10-Q cover page, with the date
the filing was made public. A value is used only for sessions strictly after its filing date
(point in time); multi-class issuers report one value per class in the same filing, summed.
Shares outstanding is not free float (insider and locked-up shares are included); it is the
nearest free, point-in-time number.

Network: data.sec.gov companyconcept JSON, one request per company, cached under
rd_home()/edgar/shares. Same User-Agent and rate as earnings.py.
"""
from __future__ import annotations

import gzip
import json
import os
import time
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import numpy as np
import pandas as pd

SECTORS = ("XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY")
SHARES_DIR = "shares"
SHARES_REFRESH_DAYS = 45  # a quarter's cover page arrives about every 90 days; refetch at half that

# (low, high, sector) inclusive SIC ranges, checked in order: the first match wins, so narrow
# exceptions come before the broad range they sit in. Each line says what it admits.
_SIC_RANGES = (
    (1311, 1389, "XLE"),   # crude oil and gas production, drilling, oilfield services
    (1000, 1499, "XLB"),   # metal and non-metal mining, quarrying
    (1520, 1531, "XLY"),   # homebuilders (GICS: consumer discretionary)
    (1500, 1799, "XLI"),   # construction and contractors
    (100, 999, "XLP"),     # agriculture, livestock, fishing (food production)
    (2000, 2199, "XLP"),   # food, beverages, tobacco
    (2200, 2399, "XLY"),   # textiles and apparel
    (2400, 2499, "XLB"),   # lumber and wood
    (2500, 2599, "XLY"),   # furniture
    (2600, 2699, "XLB"),   # paper and packaging
    (2700, 2799, "XLC"),   # printing and publishing
    (2830, 2836, "XLV"),   # pharmaceuticals, biologics, diagnostics
    (2840, 2844, "XLP"),   # soaps, cleaners, cosmetics (household and personal products)
    (2800, 2899, "XLB"),   # chemicals, plastics materials, fertilizers, paints
    (2900, 2999, "XLE"),   # petroleum refining
    (3000, 3099, "XLB"),   # rubber and plastics products
    (3100, 3199, "XLY"),   # leather and footwear
    (3200, 3399, "XLB"),   # glass, cement, primary metals (steel, aluminium)
    (3400, 3499, "XLI"),   # fabricated metal products
    (3570, 3579, "XLK"),   # computers and office machines
    (3500, 3599, "XLI"),   # industrial machinery
    (3630, 3639, "XLY"),   # household appliances
    (3640, 3699, "XLK"),   # communications equipment, semiconductors, electronic components
    (3600, 3629, "XLI"),   # electrical equipment (motors, transformers, switchgear)
    (3711, 3716, "XLY"),   # motor vehicles and bodies
    (3714, 3714, "XLY"),   # motor vehicle parts (inside the range above; kept explicit)
    (3700, 3799, "XLI"),   # aircraft, aerospace, ships, railroad equipment
    (3812, 3812, "XLI"),   # defense electronics, navigation
    (3840, 3851, "XLV"),   # medical, surgical and dental instruments, ophthalmic goods
    (3820, 3839, "XLK"),   # measuring and controlling instruments
    (3800, 3899, "XLY"),   # photographic equipment, watches
    (3900, 3999, "XLY"),   # jewellery, toys, sporting goods, misc. manufacturing
    (4950, 4959, "XLI"),   # waste management and sanitary services
    (4900, 4999, "XLU"),   # electric, gas, water utilities
    (4800, 4899, "XLC"),   # telephone, cable, broadcasting
    (4000, 4799, "XLI"),   # railroads, trucking, airlines, shipping, logistics
    (5122, 5122, "XLV"),   # drug wholesalers (distributors)
    (5140, 5149, "XLP"),   # grocery wholesalers
    (5000, 5199, "XLI"),   # other wholesale distribution
    (5400, 5499, "XLP"),   # food stores
    (5331, 5331, "XLP"),   # variety stores (big-box staples retail)
    (5912, 5912, "XLP"),   # drug stores
    (5200, 5999, "XLY"),   # other retail, restaurants
    (6500, 6553, "XLRE"),  # real estate operators, developers
    (6798, 6798, "XLRE"),  # real estate investment trusts
    (6770, 6770, None),    # blank-check companies (SPACs): no operating sector
    (6000, 6799, "XLF"),   # banks, brokers, insurers, asset managers, holding companies
    (7370, 7379, "XLK"),   # software, IT services, internet (see the module note on GOOGL/META)
    (7311, 7319, "XLC"),   # advertising
    (7000, 7099, "XLY"),   # hotels and lodging
    (7200, 7299, "XLY"),   # personal services
    (7300, 7399, "XLI"),   # other business services (staffing, security, consulting)
    (7500, 7599, "XLY"),   # auto rental and repair
    (7800, 7899, "XLC"),   # motion pictures, video, entertainment distribution
    (7900, 7999, "XLY"),   # amusement, recreation, casinos
    (8000, 8099, "XLV"),   # health services (hospitals, labs, care)
    (8200, 8299, "XLY"),   # education services
    (8700, 8799, "XLI"),   # engineering, research, management services
)


def sic_to_sector(sic) -> Optional[str]:
    """SPDR sector ETF ticker for a SIC code, or None (unknown, blank-check, non-operating)."""
    try:
        s = int(sic)
    except (TypeError, ValueError):
        return None
    for lo, hi, sec in _SIC_RANGES:
        if lo <= s <= hi:
            return sec
    return None


def parse_sic(sub: dict) -> Optional[int]:
    """The SIC code from a submissions JSON (as stored by earnings.fetch), or None."""
    v = sub.get("sic")
    try:
        return int(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def load_sic(home: Path, symbols: Iterable[str]) -> pd.DataFrame:
    """symbol, sic, sector from the cached submissions files (earnings.EDGAR_DIR)."""
    from research_desk import earnings
    rows = []
    for sym in sorted(set(symbols)):
        p = home / earnings.EDGAR_DIR / f"{earnings.sec_ticker(sym)}.json.gz"
        if not p.exists():
            continue
        try:
            with gzip.open(p, "rt") as f:
                sic = parse_sic(json.load(f))
        except Exception:  # noqa: BLE001 - unreadable cache: unknown, not a stop
            continue
        if sic is not None:
            rows.append({"symbol": sym, "sic": sic, "sector": sic_to_sector(sic)})
    return pd.DataFrame(rows, columns=["symbol", "sic", "sector"])


# ------------------------------------------------------------------ shares outstanding
def parse_shares(concept: dict) -> pd.DataFrame:
    """filed, shares from a companyconcept JSON for dei:EntityCommonStockSharesOutstanding.
    One row per filing (accession): classes reported separately in one filing are summed."""
    rows = concept.get("units", {}).get("shares", [])
    if not rows:
        return pd.DataFrame(columns=["filed", "shares"])
    df = pd.DataFrame(rows)
    if "filed" not in df or "val" not in df:
        return pd.DataFrame(columns=["filed", "shares"])
    key = "accn" if "accn" in df else "filed"
    # One filing can repeat a class's value under several "end" dates; keep each (accn, end)
    # once, then sum the classes of that filing at its latest cover date.
    df = df.drop_duplicates([c for c in (key, "end", "frame", "val") if c in df])
    last_end = df.groupby(key)["end"].transform("max") if "end" in df else None
    if last_end is not None:
        df = df[df["end"] == last_end]
    out = df.groupby(key).agg(filed=("filed", "min"), shares=("val", "sum")).reset_index(drop=True)
    out["filed"] = pd.to_datetime(out["filed"])
    out = out[out["shares"] > 0]
    return out.sort_values("filed").reset_index(drop=True)


def shares_asof(series: pd.DataFrame, symbols: pd.Series, dates: pd.Series) -> np.ndarray:
    """For each (symbol, date): the latest shares figure filed strictly before that date.
    series: symbol, filed, shares. NaN where nothing was filed before the date."""
    out = np.full(len(symbols), np.nan)
    if series is None or series.empty:
        return out
    dates = pd.to_datetime(pd.Series(dates).reset_index(drop=True))
    symbols = pd.Series(symbols).reset_index(drop=True)
    by = {s: (g["filed"].to_numpy(dtype="datetime64[ns]"), g["shares"].to_numpy(float))
          for s, g in series.sort_values("filed").groupby("symbol")}
    for i, (s, d) in enumerate(zip(symbols, dates)):
        f = by.get(s)
        if f is None or pd.isna(d):
            continue
        k = np.searchsorted(f[0], np.datetime64(d, "ns"), side="left") - 1  # filed < d
        if k >= 0:
            out[i] = f[1][k]
    return out


def fetch_shares(s, cik: int) -> dict:
    url = (f"https://data.sec.gov/api/xbrl/companyconcept/CIK{cik:010d}/dei/"
           "EntityCommonStockSharesOutstanding.json")
    r = s.get(url, timeout=30)
    if getattr(r, "status_code", 200) == 404:
        return {"units": {}}  # the issuer never tagged it (some foreign / old filers)
    r.raise_for_status()
    js = r.json()
    keep = ("end", "val", "accn", "filed", "form", "frame")
    return {"units": {"shares": [{k: x.get(k) for k in keep if k in x}
                                 for x in js.get("units", {}).get("shares", [])]}}


def update_shares(symbols: Iterable[str], home: Path, today: date, budget: int = 4000,
                  session=None, ciks: Optional[Dict[str, int]] = None) -> Dict:
    """Fetch/refresh cached shares series. Counters, rule 6: attempted / succeeded / skipped."""
    from research_desk import earnings
    d = home / earnings.EDGAR_DIR / SHARES_DIR
    d.mkdir(parents=True, exist_ok=True)
    cnt = {"attempted": 0, "succeeded": 0, "skipped": {}}

    def skip(k):
        cnt["skipped"][k] = cnt["skipped"].get(k, 0) + 1
    s = session or earnings._session()
    ciks = ciks if ciks is not None else earnings.cik_map(s)
    for sym in sorted(set(symbols)):
        t = earnings.sec_ticker(sym)
        cik = ciks.get(t)
        if cik is None:
            skip("no_cik"); continue
        p = d / f"{t}.json.gz"
        if p.exists() and (today - date.fromtimestamp(p.stat().st_mtime)).days < SHARES_REFRESH_DAYS:
            skip("cached"); continue
        if cnt["attempted"] >= budget:
            skip("budget"); continue
        cnt["attempted"] += 1
        try:
            js = fetch_shares(s, cik)
            tmp = p.with_suffix(".tmp")
            with gzip.open(tmp, "wt") as f:
                json.dump(js, f)
            os.replace(tmp, p)
            cnt["succeeded"] += 1
        except Exception as e:  # noqa: BLE001 - counted, the rest go on
            skip(type(e).__name__)
        time.sleep(earnings.REQ_GAP_S)
    return cnt


def load_shares(home: Path, symbols: Iterable[str]) -> pd.DataFrame:
    """symbol, filed, shares from the cache."""
    from research_desk import earnings
    parts = []
    for sym in sorted(set(symbols)):
        p = home / earnings.EDGAR_DIR / SHARES_DIR / f"{earnings.sec_ticker(sym)}.json.gz"
        if not p.exists():
            continue
        try:
            with gzip.open(p, "rt") as f:
                x = parse_shares(json.load(f))
        except Exception:  # noqa: BLE001 - unreadable cache: unknown
            continue
        if len(x):
            parts.append(x.assign(symbol=sym))
    if not parts:
        return pd.DataFrame(columns=["symbol", "filed", "shares"])
    return pd.concat(parts, ignore_index=True)[["symbol", "filed", "shares"]]
