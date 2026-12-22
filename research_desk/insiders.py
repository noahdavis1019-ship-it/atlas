"""Insider open-market purchases for the swing desk (head of desk, 2026-12-22).

Source: SEC "Insider Transactions Data Sets" (quarterly Form 3/4/5 extracts, free, generic User-Agent):
SUBMISSION (filing date, form type, issuer ticker), NONDERIV_TRANS (transaction date, code, shares, price),
REPORTINGOWNER (owner CIK, relationship, title). Form 4 only (amendments 4/A excluded, as edgar_events.py).

Timing: the data sets give the FILING date only (no acceptance time), so a filing is usable from the open of
the first session AFTER its filing date (add_usable). The transaction date is never used for timing.

Classification (Cohen, Malloy & Pomorski 2012, "Decoding Inside Information"): for a trade in calendar year Y,
look at the insider's trades (buys P and sales S) in years Y-1, Y-2, Y-3 that were FILED before this trade's
filing. ROUTINE = a trade in the same calendar month in each of those three years; OPPORTUNISTIC = at least
one trade in each of the three years but not routine; otherwise UNCLASSIFIED (too little history).

events(): one row per issuer and filing date with any purchase, flags known at that filing:
  opp           1 when any buyer that day is opportunistic
  cluster       1 when >= 2 distinct insiders have purchases filed in the 30 calendar days ending that day
  cluster_sep   the same, but counting one owner per filing (joint filings of related owners, e.g. a fund
                and its manager, are one buyer)
  ceo_cfo_100k  1 when a CEO or CFO (title) bought >= $100k in that day's filings
"""
from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

CLUSTER_DAYS = 30        # head of desk: >= 2 distinct insiders within 30 days
CEO_CFO_MIN_USD = 100_000
TITLE_CEO_CFO = r"(?i)\bCEO\b|chief executive|\bCFO\b|chief financial"


def _read(z: zipfile.ZipFile, name: str, cols: list) -> pd.DataFrame:
    with z.open(name) as f:
        return pd.read_csv(f, sep="\t", usecols=cols, dtype=str, quoting=3, on_bad_lines="skip")


def trades(sub: pd.DataFrame, tr: pd.DataFrame, own: pd.DataFrame) -> pd.DataFrame:
    """Open-market buys (P, acquired) and sales (S, disposed) per filing and owner."""
    sub = sub[sub["DOCUMENT_TYPE"].eq("4")]
    t = tr[(tr["TRANS_CODE"].eq("P") & tr["TRANS_ACQUIRED_DISP_CD"].eq("A"))
           | (tr["TRANS_CODE"].eq("S") & tr["TRANS_ACQUIRED_DISP_CD"].eq("D"))].copy()
    t["shares"] = pd.to_numeric(t["TRANS_SHARES"], errors="coerce")
    t["price"] = pd.to_numeric(t["TRANS_PRICEPERSHARE"], errors="coerce")
    t = t[(t["shares"] > 0) & (t["price"] > 0)]
    t["value"] = t["shares"] * t["price"]
    t["tdate"] = pd.to_datetime(t["TRANS_DATE"], format="%d-%b-%Y", errors="coerce")
    g = t.groupby(["ACCESSION_NUMBER", "TRANS_CODE"], as_index=False).agg(value_usd=("value", "sum"),
                                                                          trans_date=("tdate", "min"))
    m = g.merge(sub, on="ACCESSION_NUMBER").merge(own, on="ACCESSION_NUMBER")
    n_own = m.groupby(["ACCESSION_NUMBER", "TRANS_CODE"])["RPTOWNERCIK"].transform("size")
    out = pd.DataFrame({
        "accession": m["ACCESSION_NUMBER"], "owner": m["RPTOWNERCIK"],
        "symbol": m["ISSUERTRADINGSYMBOL"].fillna("").str.strip().str.upper(),
        "filed": pd.to_datetime(m["FILING_DATE"], format="%d-%b-%Y", errors="coerce"),
        "trans_date": m["trans_date"], "code": m["TRANS_CODE"],
        "value_usd": m["value_usd"] / n_own,   # joint filings: split the value across owners
        "title": m["RPTOWNER_TITLE"].fillna(""),
    })
    return out[out["symbol"].ne("") & out["filed"].notna() & out["trans_date"].notna()]


def read_zip(path: Path) -> pd.DataFrame:
    with zipfile.ZipFile(path) as z:
        sub = _read(z, "SUBMISSION.tsv", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERTRADINGSYMBOL"])
        tr = _read(z, "NONDERIV_TRANS.tsv", ["ACCESSION_NUMBER", "TRANS_DATE", "TRANS_CODE", "TRANS_SHARES",
                                             "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD"])
        own = _read(z, "REPORTINGOWNER.tsv", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_TITLE"])
    return trades(sub, tr, own)


def load(paths: Iterable[Path]) -> pd.DataFrame:
    return pd.concat([read_zip(Path(p)) for p in paths], ignore_index=True).drop_duplicates(
        ["accession", "owner", "code"])


def add_usable(rows: pd.DataFrame, sessions) -> pd.DataFrame:
    sess = np.sort(pd.DatetimeIndex(sessions).to_numpy(dtype="datetime64[ns]"))
    filed = rows["filed"].to_numpy(dtype="datetime64[ns]")
    j = np.searchsorted(sess, filed, side="right")
    # a filing before the calendar starts has no known next session: unknown, not the first session
    ok = (j < len(sess)) & (filed >= sess[0])
    us = np.where(ok, sess[np.minimum(j, len(sess) - 1)], np.datetime64("NaT"))
    return rows.assign(usable=pd.to_datetime(us))


def classify(rows: pd.DataFrame) -> pd.DataFrame:
    """Adds cmp (routine / opportunistic / unclassified) to every row, from prior years' filed trades."""
    r = rows.copy()
    r["_y"] = r["trans_date"].dt.year
    r["_m"] = r["trans_date"].dt.month
    lab = np.full(len(r), "unclassified", dtype=object)
    for _, g in r.groupby("owner"):
        y, m, f = g["_y"].to_numpy(), g["_m"].to_numpy(), g["filed"].to_numpy()
        for pos, i in enumerate(g.index):
            known = f < f[pos]
            years = [y[pos] - k for k in (1, 2, 3)]
            if not all((known & (y == yy)).any() for yy in years):
                continue
            routine = all((known & (y == yy) & (m == m[pos])).any() for yy in years)
            lab[r.index.get_loc(i)] = "routine" if routine else "opportunistic"
    return r.drop(columns=["_y", "_m"]).assign(cmp=lab)


def events(buys: pd.DataFrame) -> pd.DataFrame:
    """One row per (symbol, filed) with purchases: opp, cluster, ceo_cfo_100k, n_buyers, value_usd."""
    b = buys[buys["code"] == "P"].copy()
    b["ceo_cfo"] = b["title"].str.contains(TITLE_CEO_CFO, regex=True)
    rows = []
    for (s, d), g in b.groupby(["symbol", "filed"]):
        win = b[(b["symbol"] == s) & (b["filed"] <= d) & (b["filed"] > d - pd.Timedelta(days=CLUSTER_DAYS))]
        lead = win.sort_values("owner").drop_duplicates("accession") if "accession" in win else win
        rows.append({"symbol": s, "filed": d, "n_buyers": g["owner"].nunique(), "value_usd": g["value_usd"].sum(),
                     "opp": int((g["cmp"] == "opportunistic").any()),
                     "cluster": int(win["owner"].nunique() >= 2),
                     "cluster_sep": int(lead["owner"].nunique() >= 2),
                     "ceo_cfo_100k": int((g.loc[g["ceo_cfo"], "value_usd"] >= CEO_CFO_MIN_USD).any())})
    return pd.DataFrame(rows)


def build(paths: Iterable[Path], symbols, sessions, since: str = "2023-12-01") -> pd.DataFrame:
    """Event table for `symbols`: every purchase filing since `since`, classified with the full history."""
    tr = load(paths)
    names = set(symbols)
    buyers = set(tr[(tr["code"] == "P") & tr["symbol"].isin(names) & (tr["filed"] >= since)]["owner"])
    b = classify(tr[tr["owner"].isin(buyers)])
    b = b[(b["code"] == "P") & b["symbol"].isin(names)]
    ev = add_usable(events(b), sessions)
    return ev[ev["filed"] >= since].sort_values(["symbol", "filed"]).reset_index(drop=True)
