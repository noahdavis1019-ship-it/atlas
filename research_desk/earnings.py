"""Earnings flag for gap events from SEC EDGAR 8-K Item 2.02 ("Results of Operations").

Event desk rule (2026-12-17): a gap is an earnings gap when the company's own quarterly
results came out between the prior session's close and the event day's open. Automated:
an 8-K listing item 2.02 with an EDGAR acceptance time in [prior session 16:00 ET, event day
09:30 ET). Acceptance times are exact and public, so the flag is known at the open.

earn_8k: 1 earnings, 0 a reporting company with no results in the window, NaN when the
issuer never filed a 2.02 in the cached history (ETFs, funds, 6-K foreign filers): unknown,
not "no earnings".

Network: data.sec.gov submissions JSON, one request per company, cached under
rd_home()/edgar. SEC asks for a descriptive User-Agent and at most 10 requests a second.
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

ET = "America/New_York"
UA = "atlas-research-desk research bot"  # generic client name; no personal contact details
REQ_GAP_S = 0.15  # ~7 requests a second, under SEC's 10/s limit
FORMS = ("8-K", "8-K/A", "6-K")
OPEN_MIN, CLOSE_MIN = 9 * 60 + 30, 16 * 60
REFRESH_DAYS = 10  # names with an event this recent get their filings refetched nightly
EDGAR_DIR = "edgar"


def sec_ticker(sym: str) -> str:
    """Alpaca writes class shares with a dot (BRK.B); SEC's ticker file uses a dash."""
    return sym.upper().replace(".", "-")


def parse_submissions(sub: dict) -> List[dict]:
    """8-K / 6-K rows from a submissions JSON (recent block plus any older pages merged in)."""
    out = []
    blocks = [sub["filings"]["recent"]] + sub.get("_older", [])
    for b in blocks:
        for form, acc, items in zip(b["form"], b["acceptanceDateTime"], b.get("items", [""] * len(b["form"]))):
            if form in FORMS:
                out.append({"accepted": pd.Timestamp(acc).tz_convert("UTC") if pd.Timestamp(acc).tzinfo
                            else pd.Timestamp(acc, tz="UTC"), "form": form, "items": items or ""})
    return out


def _results(rows: Iterable[dict]) -> List[pd.Timestamp]:
    return sorted(r["accepted"] for r in rows
                  if r["form"].startswith("8-K") and "2.02" in str(r["items"]).split(","))


def flag(ev: pd.DataFrame, filings: Dict[str, List[dict]]) -> pd.DataFrame:
    """ev needs symbol, date, prev_date. Returns symbol, date, earn_8k."""
    res = {s: np.array([t.value for t in _results(rows)], dtype="int64") for s, rows in filings.items()}
    vals = []
    for s, d, p in zip(ev["symbol"], ev["date"], ev["prev_date"]):
        r = res.get(s)
        if r is None or len(r) == 0 or pd.isna(p):
            vals.append(np.nan)
            continue
        lo = (pd.Timestamp(p).tz_localize(ET) + pd.Timedelta(minutes=CLOSE_MIN)).tz_convert("UTC").value
        hi = (pd.Timestamp(d).tz_localize(ET) + pd.Timedelta(minutes=OPEN_MIN)).tz_convert("UTC").value
        vals.append(float(((r >= lo) & (r < hi)).any()))
    return pd.DataFrame({"symbol": ev["symbol"].to_numpy(), "date": pd.to_datetime(ev["date"]).to_numpy(),
                         "earn_8k": vals})


def agreement(fl: pd.DataFrame, tags: pd.DataFrame) -> Dict[str, int]:
    """Check against the event desk's web tags (web_cat == 'earnings' is the truth)."""
    m = fl.merge(tags[["symbol", "date", "web_cat"]], on=["symbol", "date"], how="inner")
    m = m[m["earn_8k"].notna()]
    truth, pred = m["web_cat"].eq("earnings"), m["earn_8k"].eq(1)
    return {"both": int(len(m)), "tp": int((truth & pred).sum()), "fp": int((~truth & pred).sum()),
            "fn": int((truth & ~pred).sum()), "tn": int((~truth & ~pred).sum()),
            "unknown_issuer": int(len(fl.merge(tags, on=["symbol", "date"])) - len(m))}


# ------------------------------------------------------------------ network (CI only)
def _session():
    import requests
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept-Encoding": "gzip, deflate"})
    return s


def cik_map(s) -> Dict[str, int]:
    r = s.get("https://www.sec.gov/files/company_tickers.json", timeout=30)
    r.raise_for_status()
    return {v["ticker"].upper(): int(v["cik_str"]) for v in r.json().values()}


def fetch(s, cik: int, since: date) -> dict:
    """Submissions JSON; older pages are added only when 'recent' starts after `since`."""
    url = f"https://data.sec.gov/submissions/CIK{cik:010d}.json"
    r = s.get(url, timeout=30)
    r.raise_for_status()
    sub = r.json()
    rec = sub["filings"]["recent"]
    older = []
    oldest = min(rec["filingDate"]) if rec.get("filingDate") else "9999"
    for f in sub["filings"].get("files", []):
        if oldest <= since.isoformat():
            break
        if f.get("filingTo", "") < since.isoformat():
            continue
        time.sleep(REQ_GAP_S)
        rr = s.get(f"https://data.sec.gov/submissions/{f['name']}", timeout=30)
        rr.raise_for_status()
        older.append(rr.json())
        oldest = f.get("filingFrom", oldest)
    # sic / sicDescription: the company's industry code, read by secmeta.py for the sector
    # column (head of desk 2026-12-18); same request, no extra fetch.
    return {"sic": sub.get("sic"), "sicDescription": sub.get("sicDescription"),
            "filings": {"recent": {k: rec.get(k, []) for k in ("form", "acceptanceDateTime", "items")}},
            "_older": [{k: o.get(k, []) for k in ("form", "acceptanceDateTime", "items")} for o in older]}


def _has_sic(p: Path) -> bool:
    """Cached before 2026-12-18 = written without the "sic" key: refetch it once."""
    try:
        with gzip.open(p, "rt") as f:
            return "sic" in json.load(f)
    except Exception:  # noqa: BLE001 - unreadable: refetch
        return False


FTS_URL = "https://efts.sec.gov/LATEST/search-index"
MISS_RETRY_DAYS = 30  # a ticker full-text search could not place is asked again monthly
FALLBACK_FILE = "cik_fallback.json"


def resolve_missing(s, tickers: Iterable[str], home: Path, today: date) -> Dict[str, int]:
    """CIKs for tickers missing from SEC's current list (acquired, delisted, renamed).

    EDGAR full-text search for 8-Ks quoting "NYSE: T" or "Nasdaq: T"; a hit counts only when
    the filer's display name carries the ticker, e.g. "Kenvue Inc.  (KVUE)": a release that
    merely mentions T (an acquirer's) is not T's filer. Hits and misses are cached."""
    p = home / EDGAR_DIR / FALLBACK_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    cache = json.loads(p.read_text()) if p.exists() else {}
    out = {}
    for t in sorted(set(tickers)):
        c = cache.get(t)
        if c and c.get("cik"):
            out[t] = int(c["cik"])
            continue
        if c and (today - date.fromisoformat(c["checked"])).days < MISS_RETRY_DAYS:
            continue
        cik = None
        try:
            r = s.get(FTS_URL, params={"q": f'"NYSE: {t}" OR "Nasdaq: {t}"', "forms": "8-K"}, timeout=30)
            r.raise_for_status()
            for h in r.json().get("hits", {}).get("hits", []):
                src = h.get("_source", {})
                for cik_s, name in zip(src.get("ciks", []), src.get("display_names", [])):
                    tag = name.split("(CIK")[0]
                    if f"({t})" in tag or f"({t}," in tag or f", {t})" in tag or f", {t}," in tag:
                        cik = int(cik_s)
                        break
                if cik:
                    break
        except Exception:  # noqa: BLE001 - a failed lookup is a miss for now
            pass
        cache[t] = {"cik": cik, "checked": today.isoformat()}
        if cik:
            out[t] = cik
        time.sleep(REQ_GAP_S)
    p.write_text(json.dumps(cache, indent=0, sort_keys=True))
    return out


def update(ev: pd.DataFrame, home: Path, today: date, since: date, budget: int = 4000) -> Dict:
    """Fetch/refresh cached filings for every symbol in ev. Returns counters; one company's
    failure never stops the rest."""
    d = home / EDGAR_DIR
    d.mkdir(parents=True, exist_ok=True)
    cnt = {"attempted": 0, "succeeded": 0, "skipped": {}}

    def skip(k):
        cnt["skipped"][k] = cnt["skipped"].get(k, 0) + 1
    s = _session()
    ciks = cik_map(s)
    missing = [sym for sym in set(ev["symbol"]) if sec_ticker(sym) not in ciks]
    found = resolve_missing(s, [sec_ticker(m) for m in missing], home, today)
    ciks.update(found)
    cnt["cik_fallback_found"] = len(found)
    recent = set(ev.loc[pd.to_datetime(ev["date"]) >= pd.Timestamp(today) - pd.Timedelta(days=REFRESH_DAYS), "symbol"])
    for sym in sorted(set(ev["symbol"])):
        cik = ciks.get(sec_ticker(sym))
        if cik is None:
            skip("no_cik"); continue
        p = d / f"{sec_ticker(sym)}.json.gz"
        if p.exists() and sym not in recent and _has_sic(p):
            skip("cached"); continue
        if cnt["attempted"] >= budget:
            skip("budget"); continue
        cnt["attempted"] += 1
        try:
            sub = fetch(s, cik, since)
            tmp = p.with_suffix(".tmp")
            with gzip.open(tmp, "wt") as f:
                json.dump(sub, f)
            os.replace(tmp, p)
            cnt["succeeded"] += 1
        except Exception as e:  # noqa: BLE001 - counted, the rest go on
            skip(type(e).__name__)
        time.sleep(REQ_GAP_S)
    return cnt


def load_cached(home: Path, symbols: Iterable[str]) -> Dict[str, List[dict]]:
    out = {}
    for sym in set(symbols):
        p = home / EDGAR_DIR / f"{sec_ticker(sym)}.json.gz"
        if not p.exists():
            continue
        try:
            with gzip.open(p, "rt") as f:
                out[sym] = parse_submissions(json.load(f))
        except Exception:  # noqa: BLE001 - unreadable cache: treated as unknown issuer
            p.unlink(missing_ok=True)
    return out
