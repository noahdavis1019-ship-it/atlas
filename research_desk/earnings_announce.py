"""Point-in-time "earnings date announced" table (event desk, 2026-12-20).

For the swing desk's PREK (the earnings run-up, which assumes the report date is public >= 6
sessions before the report). For each tight-set name and scheduled report in discovery
(catalysts/earnings_202.csv, scheduled = 1), find the earliest SEC filing (8-K or exhibit) filed
1-100 days before the report whose text names the report date (or the next day, for a next-morning
call) next to an earnings word. announce_date is that filing date. lead_sessions counts sessions in
(announce_date, report_date], the same way pre_earn_k counts.

Source: EDGAR full-text search (efts.sec.gov), generic client name. Many companies announce the date
only by newswire or on their IR site, with no 8-K, so a report with no row here is NOT evidence the
date was unknown: coverage is reported per name.

A second, announcement-free check: predicted = the same quarter's report a year earlier + 364 days.
pred_err_sessions is the sessions between predicted and actual. A small error means the date was
inferable from the name's own history.

Output: catalysts/earnings_announce.csv. No returns.
"""
from __future__ import annotations

import csv
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

UA = {"User-Agent": "atlas-research-desk research bot"}  # generic client name, no personal details
WINDOW_DAYS = 100        # an announcement counts only if filed 1..100 days before the report: the
                         # previous quarter's release (~91 days earlier) is inside, older text is not
NEAR = 150               # an earnings word must sit within 150 characters of the date
PRED_TOL_DAYS = 21       # "same quarter a year earlier" = a report within 3 weeks of R - 364 days

NYSE_HOLIDAYS = {
    date(2023, 1, 2), date(2023, 1, 16), date(2023, 2, 20), date(2023, 4, 7), date(2023, 5, 29),
    date(2023, 6, 19), date(2023, 7, 4), date(2023, 9, 4), date(2023, 11, 23), date(2023, 12, 25),
    date(2024, 1, 1), date(2024, 1, 15), date(2024, 2, 19), date(2024, 3, 29), date(2024, 5, 27),
    date(2024, 6, 19), date(2024, 7, 4), date(2024, 9, 2), date(2024, 11, 28), date(2024, 12, 25),
    date(2025, 1, 1), date(2025, 1, 9), date(2025, 1, 20), date(2025, 2, 17), date(2025, 4, 18),
    date(2025, 5, 26), date(2025, 6, 19), date(2025, 7, 4), date(2025, 9, 1), date(2025, 11, 27),
    date(2025, 12, 25)}

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
_DATE = re.compile(r"(?<!ended )(?<!ending )\b(" + "|".join(MONTHS) + r")\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(20\d\d))?",
                   re.I)
_WORD = re.compile(r"report|results|earnings|conference call|webcast|announce|release", re.I)


def sessions(start: date, end: date) -> List[date]:
    out, d = [], start
    while d <= end:
        if d.weekday() < 5 and d not in NYSE_HOLIDAYS:
            out.append(d)
        d += timedelta(days=1)
    return out


def lead_sessions(announced: date, report: date, sess: Sequence[date]) -> int:
    """Sessions in (announced, first session on/after report]."""
    end = next((s for s in sess if s >= report), report)
    return sum(1 for s in sess if announced < s <= end)


def announced_dates(text: str, filed: date) -> Set[date]:
    """Dates named near an earnings word. A date without a year is its next occurrence on or after
    the filing date. 'quarter ended <date>' is a period end, not a report date, and is skipped."""
    out = set()
    for m in _DATE.finditer(text):
        lo, hi = max(0, m.start() - NEAR), m.end() + NEAR
        if not _WORD.search(text[lo:hi]):
            continue
        pre = text[max(0, m.start() - 12):m.start()].lower()
        if "ended" in pre or "ending" in pre:
            continue
        mon = MONTHS.index(m.group(1).capitalize()) + 1
        day = int(m.group(2))
        try:
            if m.group(3):
                d = date(int(m.group(3)), mon, day)
            else:
                d = date(filed.year, mon, day)
                if d < filed:
                    d = date(filed.year + 1, mon, day)
        except ValueError:
            continue
        out.add(d)
    return out


def match(reports: Iterable[date], filings: Sequence[Tuple[date, Set[date]]]) -> Dict[date, date]:
    """report date -> the earliest filing date 1..WINDOW_DAYS before it that names the report date
    or the day after (a next-morning call)."""
    out = {}
    for r in reports:
        hits = [f for f, ds in filings if 0 < (r - f).days <= WINDOW_DAYS and (r in ds or r + timedelta(days=1) in ds)]
        if hits:
            out[r] = min(hits)
    return out


def predicted(report: date, history: Sequence[date]) -> Optional[date]:
    target = report - timedelta(days=364)
    near = [h for h in history if abs((h - target).days) <= PRED_TOL_DAYS]
    if not near:
        return None
    return min(near, key=lambda h: abs((h - target).days)) + timedelta(days=364)


# --------------------------------------------------------------------------- network (not unit-tested)
def _get(url: str, sleep: float = 0.12) -> bytes:
    time.sleep(sleep)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        return r.read()


QUERY = '"conference call" OR "will report" OR "will release" OR "will announce" OR "to report" OR "will host" OR "will post"'


def fts_hits(cik: int, start: str, end: str) -> List[dict]:
    out, frm = [], 0
    while True:
        q = urllib.parse.urlencode({"q": QUERY, "forms": "8-K", "ciks": f"{cik:010d}", "dateRange": "custom",
                                    "startdt": start, "enddt": end, "from": frm})
        h = json.loads(_get("https://efts.sec.gov/LATEST/search-index?" + q))["hits"]
        out += h["hits"]
        frm += 100
        if frm >= min(h["total"]["value"], 1000):
            return out


def build(names: Sequence[str], earnings_csv: Path, tickers_json: Path, out_csv: Path, cache: Path) -> dict:
    t2c = {v["ticker"]: int(v["cik_str"]) for v in json.load(open(tickers_json)).values()}
    rep: Dict[str, List[Tuple[date, str]]] = {}
    hist: Dict[str, List[date]] = {}
    for r in csv.DictReader(open(earnings_csv)):
        if r["scheduled"] != "1":
            continue
        d = date.fromisoformat(r["date"])
        hist.setdefault(r["symbol"], []).append(d)
        if date(2024, 1, 2) <= d <= date(2025, 6, 30):
            rep.setdefault(r["symbol"], []).append((d, r["when"]))
    sess = sessions(date(2022, 12, 1), date(2025, 7, 31))
    cache.mkdir(parents=True, exist_ok=True)
    rows, stats = [], {"names": 0, "no_cik": 0, "no_reports": 0, "fts_error": 0, "docs": 0}
    for t in names:
        stats["names"] += 1
        if t not in rep:
            stats["no_reports"] += 1
            continue
        cik = t2c.get(t)
        if cik is None:
            stats["no_cik"] += 1
            continue
        try:
            hits = fts_hits(cik, "2023-09-01", "2025-06-30")
        except Exception:
            stats["fts_error"] += 1
            hits = []
        rdates = [d for d, _ in rep[t]]
        filings = []
        for x in hits:
            fd = date.fromisoformat(x["_source"]["file_date"])
            if not any(0 < (r - fd).days <= WINDOW_DAYS for r in rdates):
                continue
            acc, doc = x["_id"].split(":", 1)
            p = cache / f"{t}_{acc}_{re.sub(r'[^A-Za-z0-9.]', '_', doc)}"
            if not p.exists():
                try:
                    p.write_bytes(_get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{doc}"))
                    stats["docs"] += 1
                except Exception:
                    continue
            txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", p.read_text(encoding="latin-1")))
            filings.append((fd, announced_dates(txt, fd)))
        found = match(rdates, filings)
        for d, when in rep[t]:
            a = found.get(d)
            pr = predicted(d, hist.get(t, []))
            pe = None
            if pr is not None:
                lo, hi = sorted((pr, d))
                pe = sum(1 for s in sess if lo < s <= hi) * (1 if pr <= d else -1)
            rows.append({"symbol": t, "report_date": d.isoformat(), "when": when,
                         "announce_date": a.isoformat() if a else "",
                         "lead_sessions": lead_sessions(a, d, sess) if a else "",
                         "predicted_date": pr.isoformat() if pr else "", "pred_err_sessions": "" if pe is None else pe})
    with open(out_csv, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    stats["rows"] = len(rows)
    return stats
