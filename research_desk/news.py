"""Headline -> catalyst category. Deterministic keyword rules, first match wins.

The order matters: an earnings headline that also mentions guidance is "earnings";
a headline about an analyst raising a target after earnings is still "analyst" only
if no earnings words appear. Categories are a starting vocabulary; the research
loop may refine them (and must add tests when it does).
"""
from __future__ import annotations

import re
from typing import Iterable, List, Tuple

import pandas as pd

RULES: List[Tuple[str, re.Pattern]] = [
    ("earnings", re.compile(r"\b(earnings|eps|quarterly results|q[1-4] results|q[1-4] (?:revenue|sales)|beats?|miss(?:es)?|reports? (?:q[1-4]|fourth|third|second|first)|fiscal (?:q[1-4]|quarter))\b", re.I)),
    ("guidance", re.compile(r"\b(guidance|outlook|forecast|raises (?:fy|full[- ]year)|lowers (?:fy|full[- ]year)|reaffirms)\b", re.I)),
    ("analyst", re.compile(r"\b(upgrade[sd]?|downgrade[sd]?|price target|initiates? coverage|overweight|underweight|outperform|underperform)\b", re.I)),
    ("fda", re.compile(r"\b(fda|approval|phase (?:1|2|3|i{1,3})|clinical trial|pdufa)\b", re.I)),
    ("mna", re.compile(r"\b(acquire[sd]?|acquisition|merger|to buy|takeover|buyout|deal to)\b", re.I)),
    ("contract", re.compile(r"\b(contract|awarded|partnership|agreement with)\b", re.I)),
    ("offering", re.compile(r"\b(offering|secondary|share sale|convertible notes|dilution)\b", re.I)),
    ("legal", re.compile(r"\b(lawsuit|sec probe|investigation|settlement|antitrust|subpoena|recall)\b", re.I)),
]

CATEGORIES = [name for name, _ in RULES] + ["other", "none"]


def classify(headline: str) -> str:
    for name, pat in RULES:
        if pat.search(headline or ""):
            return name
    return "other"


def summarize(headlines: Iterable[str]) -> Tuple[str, int]:
    """(dominant category, count) for the headlines in a pre-open window.

    Dominant = the first category in RULES order that any headline hits, so one
    earnings headline outranks five "other" headlines. No headlines -> ("none", 0).
    """
    hs = list(headlines)
    if not hs:
        return "none", 0
    return dominant(classify(h) for h in hs), len(hs)


def dominant(categories: Iterable[str]) -> str:
    """Highest-priority category present (RULES order), else "other"."""
    cats = set(categories)
    for name, _ in RULES:
        if name in cats:
            return name
    return "other"


def preopen_window(session: pd.Timestamp, prev_session: pd.Timestamp) -> Tuple[pd.Timestamp, pd.Timestamp]:
    """News that can move the open of `session`: prior close 16:00 -> 09:30 ET."""
    start = pd.Timestamp(prev_session.date()).tz_localize("America/New_York") + pd.Timedelta(hours=16)
    end = pd.Timestamp(session.date()).tz_localize("America/New_York") + pd.Timedelta(hours=9, minutes=30)
    return start, end
