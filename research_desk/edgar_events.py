"""Event flags from public SEC EDGAR data (event desk, 2026-12-18).

Each family becomes a flag table keyed on (symbol, filed), the date the filing became
public. Outcomes are joined elsewhere: entry is the first session open AFTER `filed`, so a
filing accepted during or after that session is never traded before it was public.

form4_buys: open-market purchases (Form 4, transaction code P, acquired) by insiders, from
the SEC "Insider Transactions Data Sets" (quarterly Form 3/4/5 extracts,
sec.gov/dera/data/form-345). One row per issuer and filing date, with:
  n_buyers      distinct insiders whose P purchases were filed that day
  n_buyers_10d  distinct insiders with P purchases filed in the 10 calendar days ending that day
  value_usd     shares x price of that day's P purchases
  officer / director / ten_pct   1 when any buyer that day holds the role
  cluster       1 when n_buyers_10d >= 2 (the "cluster vs single buy" split)

Committed as catalysts/ev_<family>.csv (head-of-desk format, 2026-12-18): symbol,
accepted_utc, family, ev_* features known at acceptance. Date-only sources (Form 4 data sets,
form.idx) get accepted_utc = 23:00 ET on the filing date, so the join enters at the NEXT open.

Network: the quarterly zips are downloaded once (SEC asks for a descriptive User-Agent and
at most 10 requests a second); parsing is pure and tested without network.
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path
from typing import Iterable

import pandas as pd

UA = "atlas-research-desk research bot"  # generic client name; no personal contact details
F345_URL = "https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{q}_form345.zip"
CLUSTER_DAYS = 10  # window for counting distinct buyers: the desk's "2+ insiders within 10 days"
CLUSTER_MIN = 2


def _read(z: zipfile.ZipFile, name: str, cols) -> pd.DataFrame:
    with z.open(name) as f:
        return pd.read_csv(io.TextIOWrapper(f, encoding="utf-8", errors="replace"), sep="\t",
                           usecols=cols, dtype=str, quoting=3)


def read_form345(zip_path: Path) -> pd.DataFrame:
    """Purchase rows from one quarterly zip: accession, filed, symbol, owner, role, shares, price."""
    with zipfile.ZipFile(zip_path) as z:
        sub = _read(z, "SUBMISSION.tsv", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE",
                                          "ISSUERTRADINGSYMBOL"])
        tr = _read(z, "NONDERIV_TRANS.tsv", ["ACCESSION_NUMBER", "TRANS_CODE", "TRANS_SHARES",
                                             "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD"])
        own = _read(z, "REPORTINGOWNER.tsv", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP"])
    return purchases(sub, tr, own)


def purchases(sub: pd.DataFrame, tr: pd.DataFrame, own: pd.DataFrame) -> pd.DataFrame:
    """Open-market buys: Form 4 (amendments excluded), code P, acquired, positive price and shares."""
    sub = sub[sub["DOCUMENT_TYPE"].eq("4")]
    t = tr[tr["TRANS_CODE"].eq("P") & tr["TRANS_ACQUIRED_DISP_CD"].eq("A")].copy()
    t["shares"] = pd.to_numeric(t["TRANS_SHARES"], errors="coerce")
    t["price"] = pd.to_numeric(t["TRANS_PRICEPERSHARE"], errors="coerce")
    t = t[(t["shares"] > 0) & (t["price"] > 0)]
    t = t.groupby("ACCESSION_NUMBER", as_index=False).agg(
        value_usd=("shares", lambda s: float((s * t.loc[s.index, "price"]).sum())))
    m = t.merge(sub, on="ACCESSION_NUMBER").merge(own, on="ACCESSION_NUMBER")
    rel = m["RPTOWNER_RELATIONSHIP"].fillna("")
    out = pd.DataFrame({
        "accession": m["ACCESSION_NUMBER"],
        "filed": pd.to_datetime(m["FILING_DATE"], format="%d-%b-%Y", errors="coerce"),
        "symbol": m["ISSUERTRADINGSYMBOL"].fillna("").str.strip().str.upper(),
        "owner": m["RPTOWNERCIK"],
        "officer": rel.str.contains("Officer").astype(int),
        "director": rel.str.contains("Director").astype(int),
        "ten_pct": rel.str.contains("TenPercentOwner").astype(int),
        # a joint filing lists several owners for one transaction table: split the value
        "value_usd": m["value_usd"] / m.groupby("ACCESSION_NUMBER")["ACCESSION_NUMBER"].transform("size"),
    })
    return out[out["symbol"].ne("") & out["filed"].notna()].drop_duplicates(["accession", "owner"])


def flags(p: pd.DataFrame) -> pd.DataFrame:
    """One row per (symbol, filed) from purchase rows; cluster counts look back CLUSTER_DAYS."""
    if p.empty:
        return pd.DataFrame(columns=["symbol", "filed", "n_buyers", "n_buyers_10d", "value_usd",
                                     "officer", "director", "ten_pct", "cluster"])
    day = p.groupby(["symbol", "filed"], as_index=False).agg(
        n_buyers=("owner", "nunique"), value_usd=("value_usd", "sum"),
        officer=("officer", "max"), director=("director", "max"), ten_pct=("ten_pct", "max"))
    n10 = []
    by_sym = {s: g for s, g in p.groupby("symbol")}
    for s, f in zip(day["symbol"], day["filed"]):
        g = by_sym[s]
        w = g[(g["filed"] > f - pd.Timedelta(days=CLUSTER_DAYS)) & (g["filed"] <= f)]
        n10.append(int(w["owner"].nunique()))
    day["n_buyers_10d"] = n10
    day["cluster"] = (day["n_buyers_10d"] >= CLUSTER_MIN).astype(int)
    day["value_usd"] = day["value_usd"].round(0)
    return day[["symbol", "filed", "n_buyers", "n_buyers_10d", "value_usd",
                "officer", "director", "ten_pct", "cluster"]].sort_values(["filed", "symbol"])


def build_form4(zip_paths: Iterable[Path]) -> pd.DataFrame:
    p = pd.concat([read_form345(Path(z)) for z in zip_paths], ignore_index=True)
    return flags(p.drop_duplicates(["accession", "owner"]))


# ------------------------------------------------------------- full-index families
# form.idx (sec.gov/Archives/edgar/full-index/YYYY/QTRn/form.idx) lists every filing once per
# company involved (a 13D appears under the subject AND under the filer). Mapping CIKs to
# exchange tickers keeps the listed party; a filer that is itself listed adds a stray row,
# which the event join drops when that symbol has no bar on the date.
IDX_FAMILIES = {
    "nt": ("NT 10-K", "NT 10-Q"),                  # late-filing notice: test as a short
    "sc13d": ("SC 13D", "SCHEDULE 13D"),           # originals only (amendments are 13D/A): first stake
    "offering": ("424B1", "424B4", "424B5"),       # priced primary offerings (424B2 notes, B3 resales out)
}


def parse_form_idx(lines: Iterable[str]) -> pd.DataFrame:
    """Rows of form.idx: form, company, cik, filed, path (columns are separated by 2+ spaces)."""
    rows = []
    for ln in lines:
        parts = [x for x in ln.rstrip("\n").split("  ") if x.strip()]
        if len(parts) < 5:
            continue
        form, company, cik, filed, path = (x.strip() for x in parts[:5])
        if not cik.isdigit():
            continue
        rows.append((form, company, int(cik), filed, path))
    return pd.DataFrame(rows, columns=["form", "company", "cik", "filed", "path"])


def index_flags(idx: pd.DataFrame, cik_to_ticker: dict, family: str) -> pd.DataFrame:
    """One row per (symbol, filed) for a family: n_filings that day and the forms seen."""
    forms = IDX_FAMILIES[family]
    d = idx[idx["form"].isin(forms)].copy()
    d["symbol"] = d["cik"].map(cik_to_ticker)
    d = d.dropna(subset=["symbol"]).drop_duplicates(["path", "symbol"])
    if d.empty:
        return pd.DataFrame(columns=["symbol", "filed", "n_filings", "forms"])
    out = d.groupby(["symbol", "filed"], as_index=False).agg(
        n_filings=("path", "nunique"), forms=("form", lambda s: "|".join(sorted(set(s)))))
    return out.sort_values(["filed", "symbol"])


def cik_tickers(company_tickers: dict) -> dict:
    """SEC company_tickers.json -> {cik: ticker}; a CIK with several tickers keeps the first."""
    out = {}
    for v in company_tickers.values():
        out.setdefault(int(v["cik_str"]), str(v["ticker"]).upper())
    return out


# ------------------------------------------------------------------ 8-K items
# Items from the submissions JSON (same source as earn_8k). One row per 8-K with any tracked
# item; accepted_utc is exact, so the join can enter at the same session's open when the
# filing was accepted before 09:30 ET and at the next open otherwise.
ITEMS_8K = {"item_502": "5.02",   # departure/appointment of officers or directors
            "item_101": "1.01",   # entry into a material definitive agreement
            "item_801": "8.01"}   # other events (buybacks live here, among much else)


def items_flags(filings: dict) -> pd.DataFrame:
    """filings: {symbol: [{'accepted': Timestamp(UTC), 'form': str, 'items': str}]}."""
    rows = []
    for sym, fl in filings.items():
        for r in fl:
            if not str(r["form"]).startswith("8-K") or str(r["form"]) == "8-K/A":
                continue
            its = {x.strip() for x in str(r["items"]).split(",")}
            hit = {k: int(v in its) for k, v in ITEMS_8K.items()}
            if any(hit.values()):
                acc = pd.Timestamp(r["accepted"])
                acc = acc.tz_localize("UTC") if acc.tzinfo is None else acc.tz_convert("UTC")
                rows.append({"symbol": sym, "accepted_utc": acc,
                             "filed": acc.tz_convert("America/New_York").strftime("%Y-%m-%d"), **hit})
    out = pd.DataFrame(rows, columns=["symbol", "accepted_utc", "filed", *ITEMS_8K])
    return out.sort_values(["accepted_utc", "symbol"]).drop_duplicates(["symbol", "accepted_utc"])


# ------------------------------------------------------------- FINRA short interest
# Squeeze family input (FINRA consolidated short interest, public API, no key). FINRA
# publishes each twice-monthly settlement about 7 business days later, after the close; the
# row is stamped 8 US business days after settlement at 23:00 ET so nothing is used early.
SI_PUBLISH_BDAYS = 8


def shortint_flags(si: pd.DataFrame) -> pd.DataFrame:
    """FINRA rows -> ev_shortint: symbol, accepted_utc, family, ev_dtc (short/ADV), ev_short_qty,
    ev_si_chg_pct. si needs symbol, settlementDate, currentShortPositionQuantity,
    averageDailyVolumeQuantity, changePercent."""
    from pandas.tseries.holiday import USFederalHolidayCalendar
    from pandas.tseries.offsets import CustomBusinessDay
    bd = CustomBusinessDay(calendar=USFederalHolidayCalendar())
    d = si.dropna(subset=["settlementDate"]).copy()
    sett = pd.to_datetime(d["settlementDate"])
    pub = (sett + SI_PUBLISH_BDAYS * bd).dt.tz_localize("America/New_York") + pd.Timedelta(hours=23)
    q = pd.to_numeric(d["currentShortPositionQuantity"], errors="coerce")
    adv = pd.to_numeric(d["averageDailyVolumeQuantity"], errors="coerce")
    out = pd.DataFrame({"symbol": d["symbol"], "accepted_utc": pub.dt.tz_convert("UTC").dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "family": "shortint", "ev_settlement": sett.dt.strftime("%Y-%m-%d"),
                        "ev_dtc": (q / adv.where(adv > 0)).round(2), "ev_short_qty": q,
                        "ev_si_chg_pct": pd.to_numeric(d["changePercent"], errors="coerce")})
    return out.drop_duplicates(["symbol", "ev_settlement"]).sort_values(["accepted_utc", "symbol"])


# 8-K Item 2.02 also carries unscheduled filings (pre-announcements, guidance cuts). Without an
# earnings calendar, a filing followed by another 2.02 from the same name within SCHEDULED_GAP_DAYS
# is treated as off-cycle and dropped. Quarterly reports are ~91 days apart, so 50 days admits
# every regular quarter and rejects a pre-announcement a few weeks before the report (swing-desk
# audit 2026-12-18: 135 such pairs in 169 names, 11.8% of discovery events). This is a calendar
# PROXY: it classifies with the later filing's date, so use it to label events, never as a
# signal known at the earlier filing.
SCHEDULED_GAP_DAYS = 50


def scheduled_202(f: pd.DataFrame, gap: int = SCHEDULED_GAP_DAYS) -> pd.Series:
    """True where a 2.02 filing is not followed by another from the same symbol within `gap` days."""
    d = pd.to_datetime(f["date"])
    nxt = d.groupby(f["symbol"]).transform(lambda s: s.sort_values().shift(-1).reindex(s.index))
    return ((nxt - d).dt.days >= gap) | nxt.isna()
