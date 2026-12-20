"""Every-day stage: one row per liquid S&P 500 name per session, not only gap days.

Head of desk (2026-12-18), for the swing desk's new families:
- industry laggard catch-up: a name lagging its sector ETF over 5 days converges;
- abnormal volume with no price move, on every day (the control table only had quiet days
  of gap names);
- gap fade by sector / float (sector and shares columns, also joined onto the bias table).

Rows are the same shape as the bias table (bias.build_daily_table: pre_* known at the open,
d0_* known at the close, out_/xout_ outcomes), so the same tree code, gates, validation and
holdout judge its nodes (tree/every_nodes.json, `--stage every`).

Universe: today's S&P 500 names that pass the liquidity floor (config.LIQ_MIN_DOLLAR_VOL,
PRICE_MIN on the raw prior close) that day. Survivorship: the list is today's, so names that
left the index before today are missing (the same caveat as atlas.picker.universe). Holds are
d1/d2/d5/d10: the families are 1-10 day swings; eod and d20 are dropped to keep the committed
file small (~190k discovery rows).
"""
from __future__ import annotations

from typing import Iterable, Optional

import numpy as np
import pandas as pd

from research_desk import bias, secmeta

FWD_KEEP = (1, 2, 5, 10)
SECTOR_RET_DAYS = 5  # the laggard window: a trading week


def sessions(daily: pd.DataFrame, symbols: Iterable[str]) -> pd.DataFrame:
    """Every session after a name's first, in the event shape bias.build_daily_table takes."""
    d = daily[daily["symbol"].isin(set(symbols))].sort_values(["symbol", "date"]).copy()
    g = d.groupby("symbol", sort=False)
    d["prev_c"] = g["c"].shift()
    d["prev_date"] = g["date"].shift()
    d = d.dropna(subset=["prev_c"])
    d["open"] = d["o"]
    d["gap_pct"] = d["open"] / d["prev_c"] - 1
    d["gap_dir"] = np.sign(d["gap_pct"]).astype(int)
    return d[["symbol", "date", "prev_date", "prev_c", "open", "gap_pct", "gap_dir"]].reset_index(drop=True)


def _returns(daily: pd.DataFrame, symbols: Iterable[str]) -> pd.DataFrame:
    """symbol, date, r1 (close-to-close that day), r5 (5 sessions through that day's close)."""
    d = daily[daily["symbol"].isin(set(symbols))].sort_values(["symbol", "date"])
    g = d.groupby("symbol", sort=False)["c"]
    return pd.DataFrame({"symbol": d["symbol"].to_numpy(), "date": d["date"].to_numpy(),
                         "r1": (d["c"] / g.shift(1) - 1).to_numpy(),
                         "r5": (d["c"] / g.shift(SECTOR_RET_DAYS) - 1).to_numpy()})


def build_every_table(daily: pd.DataFrame, symbols: Iterable[str], spy_close: Optional[pd.Series],
                      spy_open: Optional[pd.Series], sectors: Optional[pd.DataFrame] = None,
                      shares: Optional[pd.DataFrame] = None,
                      raw_factor: Optional[pd.Series] = None) -> pd.DataFrame:
    """sectors: symbol, sic, sector (secmeta.load_sic). shares: symbol, filed, shares
    (secmeta.load_shares). raw_factor: per row of sessions(), the factor that turns the
    split-adjusted prior close into the price it traded at (build.raw_prev_close / prev_c);
    used only for pre_mcap, since shares are reported unadjusted."""
    symbols = [s for s in set(symbols) if s not in secmeta.SECTORS]
    ev = sessions(daily, symbols)
    if ev.empty:
        return ev
    tab = bias.build_daily_table(ev, daily[daily["symbol"].isin(symbols)], spy_close, spy_open)
    drop = [c for c in tab.columns if c.endswith("_eod") or c.endswith("_d20")]
    tab = tab.drop(columns=drop)

    own = _returns(daily, symbols)
    tab = tab.merge(own.rename(columns={"r1": "d0_ret", "r5": "d0_ret5"}), on=["symbol", "date"], how="left")
    tab = tab.sort_values(["symbol", "date"]).reset_index(drop=True)
    tab["pre_ret1"] = tab.groupby("symbol")["d0_ret"].shift()  # yesterday's close-to-close

    sec = (sectors if sectors is not None else pd.DataFrame(columns=["symbol", "sic", "sector"]))
    tab = tab.merge(sec[["symbol", "sic", "sector"]].drop_duplicates("symbol"), on="symbol", how="left")
    etf = _returns(daily, secmeta.SECTORS).rename(columns={"symbol": "sector", "r1": "d0_sector_ret",
                                                           "r5": "d0_sector_ret5"})
    tab = tab.merge(etf, on=["sector", "date"], how="left")
    # pre_: the sector's 5-day return through the PRIOR close (the stock's pre_ret5 matches it)
    tab = tab.sort_values(["symbol", "date"]).reset_index(drop=True)
    tab["pre_sector_ret5"] = tab.groupby("symbol")["d0_sector_ret5"].shift()
    tab["pre_rel_sector5"] = tab["pre_ret5"] - tab["pre_sector_ret5"]
    tab["d0_rel_sector"] = tab["d0_ret"] - tab["d0_sector_ret"]
    tab["d0_rel_sector5"] = tab["d0_ret5"] - tab["d0_sector_ret5"]

    sh = secmeta.shares_asof(shares, tab["symbol"], tab["date"])
    tab["pre_shares"] = sh
    if raw_factor is not None:
        fac = ev.assign(_f=np.asarray(raw_factor, float))[["symbol", "date", "_f"]]
        tab = tab.merge(fac, on=["symbol", "date"], how="left")
        raw_pc = tab["prev_c"] * tab["_f"].fillna(1.0)
        tab = tab.drop(columns=["_f"])
    else:
        raw_pc = tab["prev_c"]
    tab["pre_mcap"] = raw_pc * tab["pre_shares"]
    # dollar volume is the same adjusted or not (price x volume), so turnover needs no factor
    tab["pre_turnover20"] = tab["pre_avgvol20"] * tab["prev_c"] / tab["pre_mcap"]
    return add_pre_tight(tab)


# pre_tight: proxy for "has tight weekly options" (head of desk, 2026-12-19). Admits a name whose
# PRIOR close is >= $20 and whose prior 20-day average dollar volume (prev close x pre_avgvol20) is
# >= $50M; rejects cheaper or thinner names, whose option spreads are wide. Thresholds are the head
# of desk's, not fitted: on the 2024-01..2025-06 every table they keep 491 of 499 names, 96.5% of
# rows (measured 2026-12-19). Caveats: prev_c is split-adjusted, so a pre-split price reads low;
# "a weekly is listed" is not in our data and is checked on quotes in QC.
TIGHT_PRICE_MIN = 20.0
TIGHT_ADV_MIN = 50e6


def add_pre_tight(tab: pd.DataFrame) -> pd.DataFrame:
    adv = tab["prev_c"] * tab["pre_avgvol20"]
    ok = (tab["prev_c"] >= TIGHT_PRICE_MIN) & (adv >= TIGHT_ADV_MIN)  # NaN compares False -> 0
    return tab.assign(pre_tight=ok.astype(int))


# Price-structure columns for the swing desk's M1/M3/M5 (pre-registered 2026-12-19), derived from the
# table's own d0_ret chain per name (a close index), so the committed file needs no rebuild.
# d0_hi20: today's close is a new 20-session closing high (ties count; max over the last 20 closes,
#   today included; 0 until 20 closes exist). Known at the close only (d0_).
# pre_hi20: yesterday's d0_hi20 for the same name (known at the open).
# pre_atr_q120: share of the name's PRIOR 120 pre_atr_pct values that are <= today's (NaN until 120
#   exist). Low = quiet relative to its own history; M1 admits <= 0.20 (bottom fifth), rejects the rest.
# Rows are liquid sessions only: 19 of 185,942 discovery rows follow a skipped session (measured
# 2026-12-19); the chain treats those as adjacent.
HI_WIN = 20
ATR_RANK_WIN = 120


def add_price_structure(tab: pd.DataFrame) -> pd.DataFrame:
    t = tab.sort_values(["symbol", "date"]).copy()
    sym = t["symbol"]
    c = (1 + t["d0_ret"].fillna(0.0)).groupby(sym).cumprod()
    hi = c.groupby(sym).transform(lambda s: s.rolling(HI_WIN, min_periods=HI_WIN).max())
    t["d0_hi20"] = (hi.notna() & (c >= hi - 1e-12)).astype(int)
    t["pre_hi20"] = t.groupby("symbol")["d0_hi20"].shift().fillna(0).astype(int)

    def _rank(s: pd.Series) -> pd.Series:
        return s.rolling(ATR_RANK_WIN + 1, min_periods=ATR_RANK_WIN + 1).apply(
            lambda w: float((w[:-1] <= w[-1]).mean()), raw=True)
    t["pre_atr_q120"] = t.groupby("symbol")["pre_atr_pct"].transform(_rank)
    return t


def spy_day_returns(proxy: pd.DataFrame) -> pd.Series:
    """SPY close-to-close return per date from proxy-table rows: close(t) is the next row's prev_c.
    The last date is NaN (unknown, not zero)."""
    s = proxy[proxy["symbol"] == "SPY"].sort_values("date")
    close = s["prev_c"].shift(-1).to_numpy()
    return pd.Series(close / s["prev_c"].to_numpy() - 1, index=pd.DatetimeIndex(s["date"]), name="d0_spy_ret")


def add_spy_ret(tab: pd.DataFrame, proxy: Optional[pd.DataFrame]) -> pd.DataFrame:
    if proxy is None or proxy.empty:
        return tab.assign(d0_spy_ret=np.nan)
    r = spy_day_returns(proxy)
    return tab.drop(columns=["d0_spy_ret"], errors="ignore").merge(
        r.rename_axis("date").reset_index(), on="date", how="left")


# Expected next earnings date for M2 (pre-earnings run-up, pre-registered 2026-12-19), from PAST
# reports only (8-K 2.02 dates strictly before the row's date):
#   E = last prior report + median gap (calendar days) between prior reports; needs EARN_MIN_PRIOR
#   (3: two gaps, the least that gives a median of more than one quarter's spacing).
#   Two prior reports < EARN_PAIR_DAYS apart: keep only the later (a pre-announcement or guidance 8-K
#   precedes the scheduled report; swing audit 10f1105 found 11.8% of discovery events in such pairs).
#   pre_earn_k = number of sessions in (date, first session on/after E]; NaN when unknown, when E is
#   on/before the date (overdue) or past the end of the calendar. pre_earn_n = prior reports kept.
EARN_MIN_PRIOR = 3
EARN_PAIR_DAYS = 50


def _clean_pairs(d: np.ndarray) -> np.ndarray:
    keep = []
    for x in d:
        if keep and (x - keep[-1]) < np.timedelta64(EARN_PAIR_DAYS, "D"):
            keep[-1] = x  # the later one replaces the earlier
        else:
            keep.append(x)
    return np.array(keep, dtype="datetime64[ns]")


def add_expected_earnings(tab: pd.DataFrame, earn: pd.DataFrame, sessions) -> pd.DataFrame:
    """earn: symbol, date of each known report (earn_8k == 1). sessions: the market calendar."""
    sess = np.sort(pd.DatetimeIndex(sessions).to_numpy(dtype="datetime64[ns]"))
    by = {s: np.sort(g["date"].to_numpy(dtype="datetime64[ns]")) for s, g in earn.groupby("symbol")}
    k = np.full(len(tab), np.nan)
    n = np.full(len(tab), np.nan)
    syms, dates = tab["symbol"].to_numpy(), tab["date"].to_numpy(dtype="datetime64[ns]")
    for i, (s, t) in enumerate(zip(syms, dates)):
        d = by.get(s)
        if d is None:
            continue
        prior = _clean_pairs(d[: np.searchsorted(d, t, side="left")])
        n[i] = len(prior)
        if len(prior) < EARN_MIN_PRIOR:
            continue
        gap = np.median(np.diff(prior).astype("timedelta64[D]").astype(float))
        e = prior[-1] + np.timedelta64(int(round(gap)), "D")
        j = np.searchsorted(sess, e, side="left")
        if j >= len(sess) or sess[j] <= t:
            continue
        k[i] = j - np.searchsorted(sess, t, side="right") + 1
    return tab.assign(pre_earn_k=k, pre_earn_n=n)


# pre_earn_conf_k (M2b, head of desk 2026-12-19): sessions from the row's date to the ACTUAL next
# report (earn_8k) strictly after it. This reads the future: it is valid only under the stated
# assumption that liquid large caps confirm their report date >= 6 sessions ahead, which the
# swing desk spot-checks on 10 random name-quarters (reports/2026-12-19-earnings_date_confirmation.md).
def add_known_earnings(tab: pd.DataFrame, earn: pd.DataFrame, sessions) -> pd.DataFrame:
    sess = np.sort(pd.DatetimeIndex(sessions).to_numpy(dtype="datetime64[ns]"))
    by = {s: np.sort(g["date"].to_numpy(dtype="datetime64[ns]")) for s, g in earn.groupby("symbol")}
    k = np.full(len(tab), np.nan)
    for i, (s, t) in enumerate(zip(tab["symbol"].to_numpy(), tab["date"].to_numpy(dtype="datetime64[ns]"))):
        d = by.get(s)
        if d is None:
            continue
        j = np.searchsorted(d, t, side="right")
        if j >= len(d):
            continue
        k[i] = np.searchsorted(sess, d[j], side="right") - np.searchsorted(sess, t, side="right")
    return tab.assign(pre_earn_conf_k=k)


# pre_earn_pred_k (PREK-P, head of desk 2026-12-20): sessions from the row's date to the PREDICTED first
# public session of the next report, P = (a past SCHEDULED report, catalysts/earnings_202.csv) + 364 days,
# moved to the next session if not a session, then +1 session for an after-close ('A') report (B and D:
# that session). Every past scheduled report is projected a year ahead on its own: no actual later report
# is used (catalysts/earnings_announce.csv keys predictions to actual reports, which is mild look-ahead for
# trading). Only projections from reports strictly before the row's date count; NaN when none lies ahead.
PRED_DAYS = 364


def add_predicted_earnings(tab: pd.DataFrame, rep: pd.DataFrame, sessions) -> pd.DataFrame:
    """rep: symbol, date, when (B/A/D), scheduled (earnings_202.csv)."""
    sess = np.sort(pd.DatetimeIndex(sessions).to_numpy(dtype="datetime64[ns]"))
    r = rep[rep["scheduled"] == 1]
    by = {}
    for s, g in r.groupby("symbol"):
        src = g["date"].to_numpy(dtype="datetime64[ns]")
        p = src + np.timedelta64(PRED_DAYS, "D")
        j = np.searchsorted(sess, p, side="left") + (g["when"].to_numpy() == "A").astype(int)
        ok = j < len(sess)
        order = np.argsort(p[ok])
        by[s] = (src[ok][order], sess[j[ok]][order])
    k = np.full(len(tab), np.nan)
    for i, (s, t) in enumerate(zip(tab["symbol"].to_numpy(), tab["date"].to_numpy(dtype="datetime64[ns]"))):
        v = by.get(s)
        if v is None:
            continue
        src, ps = v
        m = (src < t) & (ps > t)
        if not m.any():
            continue
        nxt = ps[m].min()
        k[i] = np.searchsorted(sess, nxt, side="right") - np.searchsorted(sess, t, side="right")
    return tab.assign(pre_earn_pred_k=k)


def seeds():
    out = []
    for dec in ("dopen", "dclose"):
        for k in FWD_KEEP:
            out.append({"id": f"E-{dec}-d{k}", "filter": "True", "side": "long", "decision": dec,
                        "hold": f"d{k}", "rationale": f"Baseline: every liquid S&P 500 name, every "
                        f"session, long from the {dec[1:]} for {k} sessions, SPY-adjusted. Splits "
                        "(sector-relative return, volume shock, size) look for an edge."})
    return out
