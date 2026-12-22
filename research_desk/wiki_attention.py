"""Retail attention from Wikipedia pageviews (event desk, 2026-12-22; Da, Engelberg & Gao 2011 with
Wikipedia standing in for Google SVI, Moat et al. 2013).

Source: Wikimedia REST pageviews API, per article, daily, agent=user (no bots), generic client name:
  https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/{title}/daily/{start}/{end}
Map: catalysts/wiki_map.csv (tight-set ticker -> en.wikipedia article; Wikidata ticker match plus
hand review, see the pre-registration).

Timing: a day's count is a UTC day, which ends at 19:00/20:00 ET on that date. Day D is therefore
usable from the open of the first session AFTER D, never on D itself. At a decision session S:
  abnormal = log(views over the 7 days S-7..S-1) - log(median of the 8 prior 7-day sums)
Only days before S enter. A series with dead weeks (zero views) is flagged: that is usually a
renamed article whose earlier views sit under the old title.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from typing import Dict, Optional, Sequence

import numpy as np
import pandas as pd

UA = {"User-Agent": "atlas-research-desk research bot"}  # generic client name, no personal details
WEEK = 7
PRIOR_WEEKS = 8


def usable_session(d: date, sessions: Sequence[date]) -> Optional[date]:
    """The first session strictly after day d."""
    for s in sessions:
        if s > d:
            return s
    return None


def abnormal(views: pd.Series, s: date) -> float:
    """views: daily counts indexed by date. NaN unless every needed day is present."""
    def wsum(end: date) -> Optional[float]:
        idx = [end - timedelta(days=i) for i in range(WEEK)]
        if any(i not in views.index for i in idx):
            return None
        return float(sum(views[i] for i in idx))
    last = wsum(s - timedelta(days=1))
    prior = [wsum(s - timedelta(days=1 + WEEK * k)) for k in range(1, PRIOR_WEEKS + 1)]
    if last is None or any(p is None for p in prior):
        return float("nan")
    med = float(np.median(prior))
    if last <= 0 or med <= 0:
        return float("nan")
    return float(np.log(last) - np.log(med))


def dead_weeks(views: pd.Series) -> int:
    """Number of 7-day blocks with zero views."""
    v = views.sort_index()
    sums = [v.iloc[i:i + WEEK].sum() for i in range(0, len(v) - WEEK + 1, WEEK)]
    return int(sum(1 for x in sums if x == 0))


def fetch(title: str, start: str, end: str, sleep: float = 0.05) -> Dict[date, float]:
    """Daily user views of one article, YYYYMMDD bounds. A day with no row means 0 views."""
    t = urllib.parse.quote(title.replace(" ", "_"), safe="")
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
           f"{t}/daily/{start}/{end}")
    time.sleep(sleep)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
        items = json.loads(r.read())["items"]
    return {date(int(x["timestamp"][:4]), int(x["timestamp"][4:6]), int(x["timestamp"][6:8])): float(x["views"])
            for x in items}


def as_series(raw: Dict[date, float], start: date, end: date) -> pd.Series:
    """Every calendar day start..end; a day the API returned no row for had 0 views."""
    days = pd.date_range(start, end).date
    return pd.Series([float(raw.get(d, 0.0)) for d in days], index=days)


def decision_sessions(sessions: Sequence[date], hold: int = 10) -> list:
    """Every `hold`-th session from the first, keeping only those whose hold ends inside the window,
    so consecutive holds never overlap (one independent cross-section per decision)."""
    return [sessions[i] for i in range(0, len(sessions), hold) if i + hold <= len(sessions) - 1]


def scores(views: Dict[str, pd.Series], at: Sequence[date]) -> pd.DataFrame:
    """Abnormal attention per (ticker, decision session); NaN rows dropped. A (ticker, session) whose
    63-day window (the 9 weeks abnormal() reads) holds a dead week is dropped: usually an article that
    did not exist yet or a rename whose earlier views sit under the old title."""
    rows = []
    for t, v in views.items():
        for s in at:
            win = v.loc[s - timedelta(days=WEEK * (PRIOR_WEEKS + 1)):s - timedelta(days=1)]
            if len(win) < WEEK * (PRIOR_WEEKS + 1) or dead_weeks(win) > 0:
                continue
            a = abnormal(v, s)
            if a == a:
                rows.append((t, s, a))
    return pd.DataFrame(rows, columns=["symbol", "session", "aa"])
