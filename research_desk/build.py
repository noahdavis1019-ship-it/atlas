"""Fetch data into the cache and build the event feature table.

Steps (each reports attempted / succeeded / skipped, Atlas rule 6):
  1. daily bars   all universe symbols, WARMUP_START -> today (incremental)
  2. hourly bars  same, for the 1h / 4h trend features (incremental)
  3. news         month files for the whole universe (current month always refreshed)
  4. events       gap / news catalysts from 1 + 3
  5. minute bars  one request per event (prev session + event session), budgeted
  6. features     one row per event with minute data -> features_all (cache)
                  and features_discovery (committed, discovery window only)
"""
from __future__ import annotations

import logging
import re
import time
import gzip
import os
import zlib
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from research_desk import bias, config, events as eventsmod, features as F, market, options
from research_desk.alpaca import Client, NY


# Cache names carry a version. v1 (first run, 2026-12-10) held IEX daily/hourly bars
# and empty 2024 news months; renaming forces a clean refetch instead of trusting them.
DAILY_FILE = "daily_sip_v2.csv.gz"
DAILY_COMPLETE = "daily_complete.json"  # symbols whose daily history was fetched from WARMUP_START
SPLITS_APPLIED = "splits_applied.json"  # (symbol, ex_date) splits the cached daily history already reflects
HOURLY_DIR = "hourly_sip_v2"
NEWS_DIR = "news_v2"
SPY_DAILY_FILE = "spy_daily_sip.csv.gz"
SPY_MIN_DIR = "spy_1m"  # one file per month, regular + extended hours

log = logging.getLogger(__name__)


def sp500() -> List[str]:
    from atlas.picker.universe import PANEL_FREE_V1_TICKERS  # current S&P 500 (survivorship: see that file)
    return list(PANEL_FREE_V1_TICKERS)


# Plain tickers (BRK.B style class shares allowed); excludes warrants / units / rights
# suffixes like ABCDW or XYZ.U and odd symbols. Leveraged / inverse ETFs move ~2-3x the
# index, so their "gaps" are the market's, counted several times over.
_TICKER = re.compile(r"^[A-Z]{1,4}(?:\.[A-Z])?$|^[A-Z]{5}$")
_LEVERED = re.compile(r"\b(?:2x|3x|ultra|ultrapro|leveraged|inverse|bull|bear|short)\b", re.I)


def universe(c, home: Path, today: date):
    """Liquid US stocks (config.LIQ_MIN_DOLLAR_VOL in any month since WARMUP_START), active
    or delisted, plus today's S&P 500. Cached in home for UNIVERSE_REFRESH_DAYS. Any failure
    falls back to the S&P 500 list and says so in the run summary."""
    p = home / "universe.json"
    if p.exists():
        cached = json.loads(p.read_text())
        if (today - date.fromisoformat(cached["date"])).days < config.UNIVERSE_REFRESH_DAYS:
            return cached["symbols"], {**cached["info"], "cached": True}
    base = sp500()
    try:
        a = pd.concat([c.assets("active"), c.assets("inactive")], ignore_index=True)
        a = a[a["exchange"].isin(config.UNIVERSE_EXCHANGES)]
        a = a[a["symbol"].astype(str).str.match(_TICKER) & ~a["name"].astype(str).str.contains(_LEVERED)]
        a = a[~(a["symbol"].str.len().eq(5) & a["symbol"].str[-1].isin(list("WURQ")))]
        cands = sorted(set(a["symbol"]) - set(base))
        liquid = []
        for batch in _chunks(cands, 100):
            m = c.bars(batch, "1Month", datetime.combine(config.WARMUP_START, datetime.min.time()),
                       datetime.combine(today, datetime.min.time()))
            if m is None or len(m) == 0:
                continue
            vw = m["vw"].fillna(m["c"])
            m = m.assign(dv=vw * m["v"] / 21.0, px=m["c"])  # ~21 sessions a month
            ok = m[(m["dv"] >= config.LIQ_MIN_DOLLAR_VOL) & (m["px"] >= config.PRICE_MIN)]
            liquid += sorted(ok["symbol"].unique())
        syms = sorted(set(base) | set(liquid))
        info = {"source": "alpaca_assets", "symbols": len(syms), "sp500": len(base),
                "candidates": len(cands), "added_liquid": len(liquid)}
    except Exception as e:  # noqa: BLE001 - rule 7: research continues on the S&P list
        log.warning("universe: %s; using the S&P 500 list", type(e).__name__)
        return base, {"source": "sp500_fallback", "symbols": len(base), "error": type(e).__name__}
    p.write_text(json.dumps({"date": today.isoformat(), "symbols": syms, "info": info}))
    return syms, info


def _read_gz(p: Path, **kw) -> Optional[pd.DataFrame]:
    """A cache file, or None if missing or unreadable. An unreadable one (run 49598250336:
    truncated gzip left by a cancelled run) is deleted so the next fetch rebuilds it."""
    if not p.exists():
        return None
    try:
        return pd.read_csv(p, **kw)
    except (EOFError, OSError, zlib.error, pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as e:
        log.warning("unreadable cache file %s (%s): dropped", p.name, type(e).__name__)
        p.unlink(missing_ok=True)
        return None


def _write_gz(df: pd.DataFrame, p: Path) -> None:
    """Write via a temp file and rename, so a run stopped mid-write leaves the old file."""
    tmp = p.with_name(p.name + ".tmp")
    # Committed tables (research_desk/data) keep 6 significant digits: full float repr made
    # scalp_discovery 117 MB, over GitHub's 100 MB push limit (build 50200919901). 6 digits is
    # 0.01 bps on a return and a tenth of a cent on a $1,000 price. Cache files stay exact.
    committed = Path(config.PKG_DIR) / "data" in Path(p).parents
    df.to_csv(tmp, index=False, compression="gzip", float_format="%.6g" if committed else None)
    os.replace(tmp, p)


def raw_prev_close(ev: pd.DataFrame, splits: Optional[pd.DataFrame]) -> pd.Series:
    """prev_c as it traded that day. Bars are split-adjusted to today, so a close before a
    split ex-date is shown divided by the split ratio: RSLS traded under $1 before its
    1-for-25 reverse split (May 2025) but its bars show those closes x25."""
    pc = ev["prev_c"].astype(float)
    if splits is None or splits.empty:
        return pc
    d = pd.to_datetime(ev["date"]).dt.normalize()
    fac = pd.Series(1.0, index=ev.index)
    for sym, ex, ratio in zip(splits["symbol"], pd.to_datetime(splits["date"]).dt.normalize(), splits["ratio"]):
        # ex-date on or after the event date: the prior close was before the split
        fac[(ev["symbol"] == sym) & (d <= ex)] *= float(ratio)
    return pc * fac


def liquid_events(ev: pd.DataFrame, daily: pd.DataFrame, splits: Optional[pd.DataFrame] = None):
    """Keep events whose 20 sessions BEFORE the gap averaged config.LIQ_MIN_DOLLAR_VOL and
    whose prior close, unadjusted for later splits, was at least config.PRICE_MIN.
    Dollar volume needs no unadjusting: close x volume is the same either way.
    Returns (kept, dropped count)."""
    if ev.empty:
        return ev, 0
    d = daily.sort_values(["symbol", "date"])
    dv = (d["c"] * d["v"]).groupby(d["symbol"]).transform(lambda x: x.rolling(20).mean().shift())
    look = d[["symbol", "date"]].assign(_dv20=dv.values)
    x = ev.merge(look, on=["symbol", "date"], how="left")
    ok = (x["_dv20"] >= config.LIQ_MIN_DOLLAR_VOL) & (raw_prev_close(x, splits) >= config.PRICE_MIN)
    kept = ev[ok.to_numpy()]
    return kept, int((~ok).sum())


def _chunks(xs, n):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


# ---------------------------------------------------------------- daily / hourly
def update_daily(c: Client, syms: List[str], home: Path, today: date,
                 splits: Optional[pd.DataFrame] = None, files: tuple = None) -> pd.DataFrame:
    """files: (bars, complete marker, splits marker); the penny stage keeps its own set."""
    DAILY_FILE_, DAILY_COMPLETE_, SPLITS_APPLIED_ = files or (DAILY_FILE, DAILY_COMPLETE, SPLITS_APPLIED)
    path = home / DAILY_FILE_
    # keep_default_na=False: tickers such as "NA" must stay tickers, not missing values
    # (run 49642572254: a symbol-less row made cumcount float); empty cells are still missing.
    old = _read_gz(path, parse_dates=["date"], keep_default_na=False, na_values=[""])
    if old is None:
        old = pd.DataFrame()
        # no readable history: nothing is complete, whatever the marker says
        (home / DAILY_COMPLETE_).unlink(missing_ok=True)
        (home / SPLITS_APPLIED_).unlink(missing_ok=True)
    tail = None if old.empty else (old["date"].max() - pd.Timedelta(days=10)).date()
    # "known" = fetched from WARMUP_START at least once (DAILY_COMPLETE). Being in the file
    # is not enough: run 49450156100 stored 3524 new names with only a 10-day tail.
    mark = home / DAILY_COMPLETE_
    known = set(json.loads(mark.read_text())) if mark.exists() else set()
    if not old.empty and not mark.exists():
        # first run with the marker: a symbol whose history starts by WARMUP_START + 10 days is complete
        first = old.groupby("symbol")["date"].min()
        known = set(first[first <= pd.Timestamp(config.WARMUP_START) + pd.Timedelta(days=10)].index)
    # Bars are split-adjusted as of the day they were fetched; a split after that leaves the
    # cached rows on the old scale and the ex-date looks like a gap. A known symbol with a
    # split not yet in SPLITS_APPLIED gets its whole history again (first run: every split).
    amark = home / SPLITS_APPLIED_
    applied = set(map(tuple, json.loads(amark.read_text()))) if amark.exists() else set()
    sp_keys = set()
    if splits is not None and not splits.empty:
        sp_keys = {(s, pd.Timestamp(d).strftime("%Y-%m-%d")) for s, d in zip(splits["symbol"], splits["date"])}
    stale = {s for s, _ in sp_keys - applied} & known & set(syms)
    if stale and not old.empty:
        old = old[~old["symbol"].isin(stale)]
    known -= stale
    # Symbols new to the universe need the full history from WARMUP_START; known ones only
    # the last 10 days (run 49450156100 gave 3524 new names a 10-day history).
    groups = [([s for s in syms if s not in known], config.WARMUP_START),
              ([s for s in syms if s in known], tail)]
    parts = []
    for group, start in groups:
        for batch in _chunks(group, 100):
            b = c.bars(batch, "1Day", datetime.combine(start, datetime.min.time()),
                       datetime.combine(today, datetime.min.time()) + timedelta(hours=23))
            if not b.empty:
                b["date"] = pd.to_datetime(b["t"].dt.date)
                parts.append(b.drop(columns=["t"]))
    new = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    df = pd.concat([old, new], ignore_index=True)
    if df.empty:
        return df
    df = df.drop_duplicates(["symbol", "date"], keep="last").sort_values(["symbol", "date"])
    _write_gz(df, path)
    mark.write_text(json.dumps(sorted(known | set(groups[0][0]))))
    amark.write_text(json.dumps(sorted(applied | sp_keys)))
    return df


def update_hourly(c: Client, syms: List[str], home: Path, today: date) -> Dict[str, int]:
    d = home / HOURLY_DIR
    d.mkdir(exist_ok=True)
    counts = {"attempted": 0, "succeeded": 0, "failed": 0}
    for batch in _chunks(syms, 25):
        counts["attempted"] += len(batch)
        olds = {s: _read_gz(d / f"{s}.csv.gz", parse_dates=["t"]) for s in batch}
        starts = [config.WARMUP_START if o is None or o.empty
                  else (pd.to_datetime(o["t"], utc=True).max().date() - timedelta(days=3)) for o in olds.values()]
        try:
            b = c.bars(batch, "1Hour", datetime.combine(min(starts), datetime.min.time()),
                       datetime.combine(today, datetime.min.time()) + timedelta(hours=23))
        except Exception as e:  # one failing batch does not stop the others (rule 7)
            counts["failed"] += len(batch)
            print(f"[hourly] batch failed: {e}")
            continue
        for s in batch:
            new = b[b["symbol"] == s].drop(columns="symbol")
            o = olds[s]
            if o is not None and not o.empty:
                o["t"] = pd.to_datetime(o["t"], utc=True).dt.tz_convert(NY)
                new = pd.concat([o, new], ignore_index=True).drop_duplicates("t", keep="last")
            _write_gz(new.sort_values("t"), d / f"{s}.csv.gz")
            counts["succeeded"] += 1
    return counts


# ---------------------------------------------------------------- SPY (market)
def update_spy(c: Client, home: Path, today: date) -> Dict[str, int]:
    """SPY daily closes (WARMUP_START on) and 1m bars per month (DISCOVERY start on).
    A month file is final once fetched after the month ended (as for news)."""
    counts = {"months_attempted": 0, "months_succeeded": 0, "months_failed": 0, "daily_failed": 0}
    try:
        b = c.bars(["SPY"], "1Day", datetime.combine(config.WARMUP_START, datetime.min.time()),
                   datetime.combine(today, datetime.min.time()) + timedelta(hours=23))
    except Exception as e:  # rule 7: keep the cached daily file; features use what is there
        print(f"[spy] daily: {e}")
        counts["daily_failed"] = 1
        b = pd.DataFrame()
    if not b.empty:
        b["date"] = pd.to_datetime(b["t"].dt.date)
        # o: SPY's open prices the market part of a gap-day-open entry (bias.py)
        _write_gz(b[["date", "o", "c"]], home / SPY_DAILY_FILE)
    d = home / SPY_MIN_DIR
    d.mkdir(exist_ok=True)
    month = date(config.DISCOVERY[0].year, config.DISCOVERY[0].month, 1)
    while month <= today:
        nxt = date(month.year + (month.month == 12), month.month % 12 + 1, 1)
        p = d / f"{month:%Y-%m}.csv.gz"
        done = d / f"{month:%Y-%m}.final"
        if not done.exists():
            counts["months_attempted"] += 1
            try:
                m = c.bars(["SPY"], "1Min", datetime.combine(month, datetime.min.time()),
                           datetime.combine(min(nxt, today + timedelta(days=1)), datetime.min.time()))
                _write_gz(m.drop(columns="symbol"), p)
                if today >= nxt:
                    done.touch()
                counts["months_succeeded"] += 1
            except Exception as e:  # rule 7: one month failing leaves the others
                counts["months_failed"] += 1
                print(f"[spy] {month:%Y-%m}: {e}")
        month = nxt
    return counts


def load_spy_daily(home: Path) -> pd.Series:
    p = home / SPY_DAILY_FILE
    if not p.exists():
        return pd.Series(dtype=float)
    x = pd.read_csv(p, parse_dates=["date"])
    return x.set_index("date")["c"].sort_index()


def load_spy_open(home: Path) -> pd.Series:
    """SPY daily opens; empty for a cache file written before opens were kept."""
    p = home / SPY_DAILY_FILE
    if not p.exists():
        return pd.Series(dtype=float)
    x = pd.read_csv(p, parse_dates=["date"])
    return x.set_index("date")["o"].sort_index() if "o" in x.columns else pd.Series(dtype=float)


# Control days: |gap| under 1%, a third of GAP_MIN, so no control day is a near-gap; and not
# within 5 sessions after one of the name's events, so a control hold never overlaps the d5
# fade it is meant to be compared with.
CONTROL_MAX_GAP = 0.01
CONTROL_GAP_SKIP = 5


def control_events(ev: pd.DataFrame, daily: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """One random quiet day of the same name per gap-up event (gap_dir +1, so with_gap is long
    and against_gap short, as for the fade). Answers: is the gap-up fade a gap effect, or
    just these (high-beta) names lagging SPY on any day? Same columns as events."""
    up = ev[ev["gap_dir"] > 0]
    if up.empty:
        return ev.iloc[0:0].copy()
    d = daily.dropna(subset=["symbol"]).sort_values(["symbol", "date"]).reset_index(drop=True)
    g = d.groupby("symbol", sort=False)
    d["prev_c"] = g["c"].shift()
    d["prev_date"] = g["date"].shift()
    d["gap_pct"] = d["o"] / d["prev_c"] - 1
    d["_i"] = g.cumcount()
    evi = up[["symbol", "date"]].merge(d[["symbol", "date", "_i"]], on=["symbol", "date"])
    rng = np.random.default_rng(seed)
    out = []
    want = up["symbol"].value_counts()
    by_sym = dict(tuple(d[d["symbol"].isin(want.index)].groupby("symbol", sort=False)))
    ev_i = evi.groupby("symbol")["_i"].apply(list).to_dict()
    for sym, n in want.sort_index().items():
        x = by_sym.get(sym)
        if x is None:
            continue
        bad = set()
        for i in ev_i.get(sym, []):
            bad.update(range(i, i + CONTROL_GAP_SKIP + 1))
        pool = x[(x["gap_pct"].abs() < CONTROL_MAX_GAP) & ~x["_i"].isin(bad)
                 & (x["date"] >= pd.Timestamp(config.DISCOVERY[0]))]
        if pool.empty:
            continue
        out.append(pool.iloc[np.sort(rng.choice(len(pool), size=min(int(n), len(pool)), replace=False))])
    if not out:
        return ev.iloc[0:0].copy()
    c = pd.concat(out).rename(columns={"o": "open"})
    c = c.assign(gap_dir=1, news_cat="control", news_n=0, intraday_news_n=0)
    return c[["symbol", "date", "prev_date", "prev_c", "open", "gap_pct", "gap_dir",
              "news_cat", "news_n", "intraday_news_n"]].reset_index(drop=True)


def write_control_table(ev: pd.DataFrame, daily: pd.DataFrame, home: Path,
                        splits: Optional[pd.DataFrame] = None) -> Dict[str, int]:
    """Discovery-window control table (config.DAILY_CONTROL), built like the bias table."""
    ctl = control_events(ev, daily)
    ctl, dropped = liquid_events(ctl, daily, splits)
    tab = bias.build_daily_table(ctl, daily, load_spy_daily(home), load_spy_open(home))
    if tab.empty:
        return {"rows": 0, "dropped_illiquid": dropped}
    disc = tab[pd.to_datetime(tab["date"]) <= pd.Timestamp(config.DISCOVERY[1])]
    config.DAILY_CONTROL.parent.mkdir(parents=True, exist_ok=True)
    _write_gz(disc, config.DAILY_CONTROL)
    return {"rows": int(len(disc)), "dropped_illiquid": dropped}


SCALP_MIN_DIR = "scalp_1m"  # <symbol>/<YYYY-MM>.csv.gz, regular + extended hours


def update_scalp_minutes(c: Client, home: Path, today: date,
                         budget: int = config.SCALP_MONTH_BUDGET) -> Dict[str, int]:
    """1-minute bars per scalp symbol and month, from the month before DISCOVERY (ATR /
    volume baselines). A month is final once fetched after it ended; the current month is
    fetched again each run. budget caps symbol-months per run; the rest wait (counted)."""
    counts = {"attempted": 0, "succeeded": 0, "failed": 0, "deferred_budget": 0}
    first = date(config.DISCOVERY[0].year - (config.DISCOVERY[0].month == 1),
                 (config.DISCOVERY[0].month - 2) % 12 + 1, 1)
    for sym in config.SCALP_SYMBOLS:
        d = home / SCALP_MIN_DIR / sym
        d.mkdir(parents=True, exist_ok=True)
        month = first
        while month <= today:
            nxt = date(month.year + (month.month == 12), month.month % 12 + 1, 1)
            if not (d / f"{month:%Y-%m}.final").exists():
                if counts["attempted"] >= budget:
                    counts["deferred_budget"] += 1
                else:
                    counts["attempted"] += 1
                    try:
                        m = c.bars([sym], "1Min", datetime.combine(month, datetime.min.time()),
                                   datetime.combine(min(nxt, today + timedelta(days=1)), datetime.min.time()))
                        _write_gz(m.drop(columns="symbol"), d / f"{month:%Y-%m}.csv.gz")
                        if today >= nxt:
                            (d / f"{month:%Y-%m}.final").touch()
                        counts["succeeded"] += 1
                    except Exception as e:  # rule 7: one month failing leaves the others
                        counts["failed"] += 1
                        print(f"[scalp] {sym} {month:%Y-%m}: {type(e).__name__}")
            month = nxt
    return counts


def write_scalp_table(home: Path) -> Dict[str, int]:
    """Scalp stage table (scalp.py) from the cached minutes of every scalp symbol whose months
    are all present; a symbol with a missing month waits (so no session is half-built)."""
    from research_desk import scalp
    mins, waiting = {}, 0
    for sym in config.SCALP_SYMBOLS:
        files = sorted((home / SCALP_MIN_DIR / sym).glob("*.csv.gz"))
        frames = [f for f in (_read_gz(p) for p in files) if f is not None and not f.empty]
        if not frames:
            waiting += 1
            continue
        mins[sym] = pd.concat(frames, ignore_index=True)
    tab = scalp.build_scalp_table(mins)
    if tab.empty:
        return {"rows": 0, "symbols": 0, "symbols_waiting": waiting}
    tab = tab[tab["date"] >= pd.Timestamp(config.DISCOVERY[0])]
    _write_gz(tab, home / config.SCALP_ALL)
    disc = tab[tab["date"] <= pd.Timestamp(config.DISCOVERY[1])]
    config.SCALP_DISCOVERY.parent.mkdir(parents=True, exist_ok=True)
    _write_gz(disc, config.SCALP_DISCOVERY)
    return {"rows": int(len(tab)), "discovery_rows_committed": int(len(disc)),
            "symbols": len(mins), "symbols_waiting": waiting}


PENNY_FILES = ("penny_daily.csv.gz", "penny_daily_complete.json", "penny_splits_applied.json")


def penny_universe(c, home: Path, today: date):
    """Names that spent a month at $1-$5 with >= PENNY_MIN_DOLLAR_VOL a day since
    WARMUP_START (active or delisted). Cached like universe()."""
    p = home / "penny_universe.json"
    if p.exists():
        cached = json.loads(p.read_text())
        if (today - date.fromisoformat(cached["date"])).days < config.UNIVERSE_REFRESH_DAYS:
            return cached["symbols"], {**cached["info"], "cached": True}
    a = pd.concat([c.assets("active"), c.assets("inactive")], ignore_index=True)
    a = a[a["exchange"].isin(config.UNIVERSE_EXCHANGES)]
    a = a[a["symbol"].astype(str).str.match(_TICKER) & ~a["name"].astype(str).str.contains(_LEVERED)]
    a = a[~(a["symbol"].str.len().eq(5) & a["symbol"].str[-1].isin(list("WURQ")))]
    out, batches, failed = [], 0, 0
    for batch in _chunks(sorted(set(a["symbol"])), 100):
        batches += 1
        try:
            m = c.bars(batch, "1Month", datetime.combine(config.WARMUP_START, datetime.min.time()),
                       datetime.combine(today, datetime.min.time()))
        except Exception:  # noqa: BLE001 - counted; the other batches go on
            failed += 1
            continue
        if m is None or len(m) == 0:
            continue
        vw = m["vw"].fillna(m["c"])
        m = m.assign(dv=vw * m["v"] / 21.0, px=m["c"])
        ok = m[(m["dv"] >= config.PENNY_MIN_DOLLAR_VOL) & (m["px"] >= config.PENNY_PRICE_MIN)
               & (m["px"] < config.PENNY_PRICE_MAX)]
        out += sorted(ok["symbol"].unique())
    syms = sorted(set(out))
    info = {"symbols": len(syms), "batches": batches, "failed_batches": failed}
    p.write_text(json.dumps({"date": today.isoformat(), "symbols": syms, "info": info}))
    return syms, info


def penny_stage(c, home: Path, today: date) -> (pd.DataFrame, Dict):
    """Universe, daily bars, events and table for the penny stage. Returns its events (for the
    earnings flag) and counters."""
    from research_desk import penny
    syms, info = penny_universe(c, home, today)
    out = {"universe": info}
    if not syms:
        return pd.DataFrame(), {**out, "rows": 0}
    psplits, out["splits"] = update_splits(c, syms, config.WARMUP_START, today)
    pdaily = update_daily(c, syms, home, today, psplits, files=PENNY_FILES)
    out["daily_rows"] = int(len(pdaily))
    ev = penny.penny_events(pdaily, psplits)
    ev = ev[pd.to_datetime(ev["date"]) >= pd.Timestamp(config.DISCOVERY[0])] if len(ev) else ev
    tab = penny.build_penny_table(ev, pdaily, load_spy_daily(home), load_spy_open(home))
    if tab.empty:
        return ev, {**out, "rows": 0}
    _write_gz(tab, home / config.PENNY_ALL)
    disc = tab[pd.to_datetime(tab["date"]) <= pd.Timestamp(config.DISCOVERY[1])]
    config.PENNY_DISCOVERY.parent.mkdir(parents=True, exist_ok=True)
    _write_gz(disc, config.PENNY_DISCOVERY)
    out.update({"events": int(len(ev)), "rows": int(len(tab)), "discovery_rows_committed": int(len(disc))})
    return ev, out


def load_sec_meta() -> (pd.DataFrame, pd.DataFrame):
    """Committed sector and shares files (secmeta.py); empty frames when absent."""
    sec = pd.read_csv(config.SECTOR_FILE, keep_default_na=False, na_values=[""]) \
        if config.SECTOR_FILE.exists() else pd.DataFrame(columns=["symbol", "sic", "sector"])
    sh = pd.read_csv(config.SHARES_FILE, parse_dates=["filed"], keep_default_na=False, na_values=[""]) \
        if config.SHARES_FILE.exists() else pd.DataFrame(columns=["symbol", "filed", "shares"])
    return sec, sh


def add_sec_meta(tab: pd.DataFrame, splits: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """sector, sic, pre_shares, pre_mcap, pre_turnover20 on an event-shaped table (bias,
    control). pre_mcap uses the prior close as it traded (raw_prev_close): shares are
    reported unadjusted. Unknown issuer: NaN, never a guess."""
    from research_desk import secmeta
    if tab.empty:
        return tab
    sec, sh = load_sec_meta()
    tab = tab.drop(columns=[c for c in ("sic", "sector") if c in tab.columns])
    tab = tab.merge(sec[["symbol", "sic", "sector"]].drop_duplicates("symbol"), on="symbol", how="left")
    tab["pre_shares"] = secmeta.shares_asof(sh, tab["symbol"], tab["date"])
    tab["pre_mcap"] = raw_prev_close(tab, splits).to_numpy() * tab["pre_shares"].to_numpy()
    tab["pre_turnover20"] = tab["pre_avgvol20"] * tab["prev_c"] / tab["pre_mcap"]
    return tab


def write_secmeta(symbols: List[str], home: Path, today: date) -> Dict:
    """Sector (SIC) and shares outstanding for `symbols` (secmeta.py). Fetches only with
    config.EDGAR_ON; always rewrites the committed files from the cache when it has rows."""
    from research_desk import earnings, secmeta
    out = {}
    if config.EDGAR_ON:
        stub = pd.DataFrame({"symbol": sorted(set(symbols)), "date": pd.Timestamp(config.DISCOVERY[0])})
        out["submissions"] = earnings.update(stub, home, today, since=config.DISCOVERY[0] - timedelta(days=31))
        out["shares_fetch"] = secmeta.update_shares(symbols, home, today)
    sec = secmeta.load_sic(home, symbols)
    sh = secmeta.load_shares(home, symbols)
    config.SECTOR_FILE.parent.mkdir(parents=True, exist_ok=True)
    if len(sec):
        sec.sort_values("symbol").to_csv(config.SECTOR_FILE, index=False)
    if len(sh):
        sh.sort_values(["symbol", "filed"]).to_csv(config.SHARES_FILE, index=False, date_format="%Y-%m-%d")
    out.update({"symbols": len(set(symbols)), "with_sector": int(sec["sector"].notna().sum()) if len(sec) else 0,
                "with_shares": int(sh["symbol"].nunique()) if len(sh) else 0})
    return out


def write_every_table(daily: pd.DataFrame, symbols: List[str], home: Path,
                      splits: Optional[pd.DataFrame] = None) -> Dict:
    """Every-day stage table (everyday.py): liquid S&P 500 names, every session."""
    from research_desk import earnings, everyday
    syms = sorted(set(symbols) & set(daily["symbol"]))
    ev = everyday.sessions(daily, syms)
    if ev.empty:
        return {"rows": 0, "symbols": 0}
    kept, dropped = liquid_events(ev, daily, splits)
    fac = raw_prev_close(ev, splits) / ev["prev_c"].astype(float)
    sec, sh = load_sec_meta()
    tab = everyday.build_every_table(daily, syms, load_spy_daily(home), load_spy_open(home),
                                     sec, sh, raw_factor=fac.to_numpy())
    tab = tab.merge(kept[["symbol", "date"]], on=["symbol", "date"], how="inner")
    fl = earnings.flag(tab[["symbol", "date", "prev_date"]].assign(
        date=pd.to_datetime(tab["date"]), prev_date=pd.to_datetime(tab["prev_date"])),
        earnings.load_cached(home, syms))
    tab = tab.merge(fl, on=["symbol", "date"], how="left")
    tab = tab[pd.to_datetime(tab["date"]) >= pd.Timestamp(config.DISCOVERY[0])]
    _write_gz(tab, home / config.EVERY_ALL)
    disc = tab[pd.to_datetime(tab["date"]) <= pd.Timestamp(config.DISCOVERY[1])]
    config.EVERY_DISCOVERY.parent.mkdir(parents=True, exist_ok=True)
    _write_gz(disc, config.EVERY_DISCOVERY)
    return {"symbols": len(syms), "rows": int(len(tab)), "dropped_illiquid": int(dropped),
            "discovery_rows_committed": int(len(disc)),
            "with_sector": int(tab["sector"].notna().sum()), "with_shares": int(tab["pre_shares"].notna().sum()),
            "earn_known": int(tab["earn_8k"].notna().sum())}


def write_proxy_table(daily: pd.DataFrame, home: Path) -> Dict:
    """Futures-proxy stage table (proxy.py) from the daily bars of the 9 tracking ETFs."""
    from research_desk import proxy
    have = sorted(set(daily["symbol"]) & set(proxy.GROUP))
    tab = proxy.build_proxy_table(daily, load_spy_daily(home))
    if tab.empty:
        return {"rows": 0, "proxies_in_daily": have}
    _write_gz(tab, home / config.PROXY_ALL)
    disc = tab[pd.to_datetime(tab["date"]) <= pd.Timestamp(config.DISCOVERY[1])]
    config.PROXY_DISCOVERY.parent.mkdir(parents=True, exist_ok=True)
    _write_gz(disc, config.PROXY_DISCOVERY)
    return {"rows": int(len(tab)), "discovery_rows_committed": int(len(disc)),
            "proxies_missing": sorted(set(proxy.GROUP) - set(have))}


def write_events_table(daily: pd.DataFrame, home: Path, splits: Optional[pd.DataFrame] = None) -> Dict:
    """Events stage table (catalyst_stage.py) from the event desk's catalysts/ev_*.csv files."""
    from research_desk import catalyst_stage as cs
    flags = cs.load_flags()
    if flags.empty:
        return {"rows": 0, "flag_files": 0}
    dropped: Dict = {}
    tab = cs.build_events_table(flags, daily, load_spy_daily(home), load_spy_open(home), splits, dropped)
    if tab.empty:
        return {"rows": 0, "flags": int(len(flags)), "dropped": dropped}
    _write_gz(tab, home / config.EVENTS_ALL)
    disc = tab[pd.to_datetime(tab["date"]) <= pd.Timestamp(config.DISCOVERY[1])]
    config.EVENTS_DISCOVERY.parent.mkdir(parents=True, exist_ok=True)
    _write_gz(disc, config.EVENTS_DISCOVERY)
    return {"flags": int(len(flags)), "rows": int(len(tab)), "unmatched": int(len(flags) - len(tab)),
            "by_family": tab["family"].value_counts().to_dict(), "discovery_rows_committed": int(len(disc)),
            "dropped": dropped}


def write_levels_table(daily: pd.DataFrame, syms, home: Path) -> Dict:
    """Discount-levels stage table (levels.py) for the S&P names in the daily bars, kept to
    sessions where the name was liquid (LIQ_MIN_DOLLAR_VOL, PRICE_MIN, as the gap stages)."""
    from research_desk import levels
    d = daily[daily["symbol"].isin(set(syms))].sort_values(["symbol", "date"])
    tab = levels.build_levels_table(d, load_spy_daily(home))
    if tab.empty:
        return {"rows": 0}
    dv = d.assign(dv=d["c"] * d["v"])
    dv["dv20"] = dv.groupby("symbol")["dv"].transform(lambda s: s.rolling(20).mean().shift())
    dv["pc"] = dv.groupby("symbol")["c"].shift()
    tab = tab.merge(dv[["symbol", "date", "dv20", "pc"]], on=["symbol", "date"], how="left")
    n0 = len(tab)
    tab = tab[(tab["dv20"] >= config.LIQ_MIN_DOLLAR_VOL) & (tab["pc"] >= config.PRICE_MIN)]
    tab = tab.drop(columns=["dv20", "pc"])
    _write_gz(tab, home / config.LEVELS_ALL)
    disc = tab[pd.to_datetime(tab["date"]) <= pd.Timestamp(config.DISCOVERY[1])]
    config.LEVELS_DISCOVERY.parent.mkdir(parents=True, exist_ok=True)
    _write_gz(disc, config.LEVELS_DISCOVERY)
    return {"rows": int(len(tab)), "dropped_illiquid": int(n0 - len(tab)),
            "symbols": int(tab["symbol"].nunique()), "discovery_rows_committed": int(len(disc))}


def write_daily_table(ev: pd.DataFrame, daily: pd.DataFrame, home: Path,
                      splits: Optional[pd.DataFrame] = None) -> Dict[str, int]:
    """Stage 1 table (bias.py) for every event, minute file or not. Written before the
    minute step so a later failure still leaves the bias table for the night."""
    tab = bias.build_daily_table(ev, daily, load_spy_daily(home), load_spy_open(home))
    if tab.empty:
        return {"rows": 0}
    tab = add_sec_meta(tab, splits)
    _write_gz(tab, home / config.DAILY_ALL)
    disc = tab[pd.to_datetime(tab["date"]) <= pd.Timestamp(config.DISCOVERY[1])]
    config.DAILY_DISCOVERY.parent.mkdir(parents=True, exist_ok=True)
    _write_gz(disc, config.DAILY_DISCOVERY)
    return {"rows": int(len(tab)), "discovery_rows_committed": int(len(disc))}


class SpyMinutes:
    """Regular-session SPY 1m bars by date. Every month read is kept: ~8k regular bars a
    month, a few hundred thousand rows in all, so events can stay sorted by symbol."""
    def __init__(self, home: Path):
        self.home, self.months, self.by_day = home, set(), {}

    def day(self, day) -> Optional[pd.DataFrame]:
        day = pd.Timestamp(day)
        key = f"{day:%Y-%m}"
        if key not in self.months:
            self.months.add(key)
            p = self.home / SPY_MIN_DIR / f"{key}.csv.gz"
            m = _read_gz(p)
            if m is not None:
                m["t"] = pd.to_datetime(m["t"], utc=True).dt.tz_convert(NY)
                mins = m["t"].dt.hour * 60 + m["t"].dt.minute
                m = m[(mins >= 570) & (mins < 960)]
                self.by_day.update({k: g.reset_index(drop=True) for k, g in m.groupby(m["t"].dt.date)})
        return self.by_day.get(day.date())


def load_hourly(home: Path, sym: str) -> pd.DataFrame:
    p = home / HOURLY_DIR / f"{sym}.csv.gz"
    h = _read_gz(p)
    if h is None:
        # Hourly is S&P-only (run()): other names get an empty, correctly typed frame.
        return pd.DataFrame({"t": pd.Series(dtype=f"datetime64[ns, {NY}]"), "c": pd.Series(dtype=float)})
    h["t"] = pd.to_datetime(h["t"], utc=True).dt.tz_convert(NY)
    return h


# ---------------------------------------------------------------- news
def update_news(c: Client, syms: List[str], home: Path, today: date) -> pd.DataFrame:
    d = home / NEWS_DIR
    d.mkdir(exist_ok=True)
    month = date(config.WARMUP_START.year, config.WARMUP_START.month, 1)
    current = date(today.year, today.month, 1)
    frames = []
    counts_by_month: Dict[str, int] = {}
    update_news.last_counts = counts_by_month  # reported by run()
    while month <= current:
        nxt = date(month.year + (month.month == 12), month.month % 12 + 1, 1)
        p = d / f"{month:%Y-%m}.json.gz"
        stored = None
        if p.exists():
            with gzip.open(p, "rt") as fh:
                stored = json.load(fh)
        # A month file is final only if it was fetched after the month ended.
        if stored is None or date.fromisoformat(stored["fetched"]) <= nxt:
            rows = []
            for batch in _chunks(syms, 50):  # small symbol lists per request
                rows += c.news(batch, datetime.combine(month, datetime.min.time()),
                               datetime.combine(min(nxt, today + timedelta(days=1)), datetime.min.time()))
            stored = {"fetched": today.isoformat(), "rows": rows}
            with gzip.open(p, "wt") as fh:
                json.dump(stored, fh)
        rows = stored["rows"]
        counts_by_month[f"{month:%Y-%m}"] = len(rows)
        uni = set(syms)
        recs = [{"symbol": s, "t": r["t"], "headline": r["headline"]}
                for r in rows for s in r.get("symbols", []) if s in uni]
        if recs:
            frames.append(pd.DataFrame(recs))
        month = nxt
    if not frames:
        return pd.DataFrame(columns=["symbol", "t", "headline"])
    n = pd.concat(frames, ignore_index=True).drop_duplicates()
    n["t"] = pd.to_datetime(n["t"], utc=True).dt.tz_convert(NY)
    return n


# ---------------------------------------------------------------- minute bars
def minute_path(home: Path, sym: str, day) -> Path:
    return home / "minute" / sym / f"{pd.Timestamp(day):%Y-%m-%d}.csv.gz"


def fetch_minutes(c: Client, ev: pd.DataFrame, home: Path, budget: int, today: date) -> Dict:
    """Fetch missing minute files. Order: today's events, discovery, validation, holdout."""
    counts = {"needed": 0, "attempted": 0, "succeeded": 0, "failed": 0, "deferred_budget": 0}
    ev = ev.copy()
    d = pd.to_datetime(ev["date"])
    prio = np.select([d.dt.date == today,
                      d <= pd.Timestamp(config.DISCOVERY[1]),
                      d <= pd.Timestamp(config.VALIDATION[1])], [0, 1, 2], 3)
    ev = ev.assign(_p=prio).sort_values(["_p", "date"])
    for _, e in ev.iterrows():
        p = minute_path(home, e["symbol"], e["date"])
        if p.exists():
            continue
        counts["needed"] += 1
        if counts["attempted"] >= budget:
            counts["deferred_budget"] += 1
            continue
        counts["attempted"] += 1
        start = datetime.combine(pd.Timestamp(e["prev_date"]).date(), datetime.min.time()) + timedelta(hours=4)
        end = datetime.combine(pd.Timestamp(e["date"]).date(), datetime.min.time()) + timedelta(hours=20)
        try:
            m = c.bars([e["symbol"]], "1Min", start, end)
        except Exception as ex:
            counts["failed"] += 1
            print(f"[minute] {e['symbol']} {pd.Timestamp(e['date']).date()}: {ex}")
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        _write_gz(m.drop(columns="symbol"), p)
        counts["succeeded"] += 1
    return counts


def option_path(home: Path, sym: str, day) -> Path:
    return home / "options" / sym / f"{pd.Timestamp(day):%Y-%m-%d}.json"


def fetch_option_flow(c: Client, ev: pd.DataFrame, home: Path, budget: int, today: date,
                      max_seconds: Optional[float] = None) -> Dict:
    """Call/put volume per event (options.flow), cached as one small JSON per event.
    Same priority as minute files. A failed event is counted and retried next run."""
    counts = {"needed": 0, "attempted": 0, "succeeded": 0, "failed": 0, "deferred_budget": 0,
              "before_history": 0, "no_contracts": 0, "deferred_time": 0}
    max_seconds = config.OPTION_FLOW_MAX_MINUTES * 60 if max_seconds is None else max_seconds
    t0 = time.monotonic()
    d = pd.to_datetime(ev["date"])
    prio = np.select([d.dt.date == today, d <= pd.Timestamp(config.DISCOVERY[1]),
                      d <= pd.Timestamp(config.VALIDATION[1])], [0, 1, 2], 3)
    for _, e in ev.assign(_p=prio).sort_values(["_p", "date"]).iterrows():
        if pd.Timestamp(e["date"]) < pd.Timestamp(config.OPTIONS_START):
            counts["before_history"] += 1
            continue
        p = option_path(home, e["symbol"], e["date"])
        if p.exists():
            continue
        counts["needed"] += 1
        if counts["attempted"] >= budget:
            counts["deferred_budget"] += 1
            continue
        if time.monotonic() - t0 >= max_seconds:
            counts["deferred_time"] += 1  # the job has a hard limit; the rest waits a night
            continue
        counts["attempted"] += 1
        try:
            raw = options.flow(c, e["symbol"], e["date"], e["prev_date"], float(e["prev_c"]))
        except Exception as ex:  # noqa: BLE001 - failure isolation: counted, retried next run
            counts["failed"] += 1
            print(f"[options] {e['symbol']} {pd.Timestamp(e['date']).date()}: {type(ex).__name__}")
            continue
        counts["no_contracts"] += raw.get("contracts", 0) == 0
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(raw))
        counts["succeeded"] += 1
    return counts


def load_option_flow(home: Path, sym: str, day) -> Optional[Dict]:
    p = option_path(home, sym, day)
    return json.loads(p.read_text()) if p.exists() else None


def load_minutes(home: Path, sym: str, day) -> Optional[pd.DataFrame]:
    m = _read_gz(minute_path(home, sym, day))
    if m is None:
        return None
    if m.empty:
        return m
    m["t"] = pd.to_datetime(m["t"], utc=True).dt.tz_convert(NY)
    return m


# ---------------------------------------------------------------- features
def build_features(ev: pd.DataFrame, daily: pd.DataFrame, home: Path) -> (pd.DataFrame, Dict):
    counts = {"events": int(len(ev)), "built": 0, "skipped": {}, "market_adjusted": 0, "open_repaired": 0}
    spy_daily = load_spy_daily(home)
    spy_min = SpyMinutes(home)
    ctx = F.daily_context(daily, spy_close=spy_daily if len(spy_daily) else None)
    ev = ev.merge(ctx, on=["symbol", "date"], how="left").sort_values(["symbol", "date"])
    rows = []
    hourly_cache: Dict[str, pd.DataFrame] = {}
    for _, e in ev.iterrows():
        try:
            m = load_minutes(home, e["symbol"], e["date"])
            if m is None:
                counts["skipped"]["no_minute_file"] = counts["skipped"].get("no_minute_file", 0) + 1
                continue
            if not m.empty:
                reg = m[(m["t"].dt.date == pd.Timestamp(e["date"]).date())
                        & (m["t"].dt.hour * 60 + m["t"].dt.minute >= 570) & (m["t"].dt.hour * 60 + m["t"].dt.minute < 960)]
                if len(reg):
                    fix = F.repair_open(e, reg)
                    if fix["repaired"]:
                        counts["open_repaired"] += 1
                        if not fix["still_gap"]:
                            counts["skipped"]["gap_was_bad_print"] = counts["skipped"].get("gap_was_bad_print", 0) + 1
                            continue
                        e = e.copy()
                        e["open"], e["gap_pct"], e["gap_dir"] = fix["open"], fix["gap_pct"], fix["gap_dir"]
            mf = F.minute_features(m, e) if not m.empty else None
            if mf is None:
                counts["skipped"]["thin_minute_data"] = counts["skipped"].get("thin_minute_data", 0) + 1
                continue
            if e["symbol"] not in hourly_cache:
                hourly_cache = {e["symbol"]: load_hourly(home, e["symbol"])}  # one symbol in memory at a time
            cutoff = pd.Timestamp(e["date"]).tz_localize(NY) + pd.Timedelta(hours=4)
            hf = F.hourly_trend_at(hourly_cache[e["symbol"]], cutoff)
            row = {**e.to_dict(), **mf, **hf}
            row.update(F.daily_outcomes(pd.Series(row)))
            row.update(options.features(load_option_flow(home, e["symbol"], e["date"]), int(e["gap_dir"])))
            if len(spy_daily):
                x = market.excess(row, spy_min.day(e["date"]), spy_daily)
                row.update(x)
                counts["market_adjusted"] += bool(x)
            rows.append(row)
            counts["built"] += 1
        except Exception as ex:  # noqa: BLE001 - rule 7: one bad event never stops the build
            counts["skipped"]["feature_error"] = counts["skipped"].get("feature_error", 0) + 1
            if counts["skipped"]["feature_error"] <= 5:
                log.warning("features %s %s: %s", e["symbol"], pd.Timestamp(e["date"]).date(), type(ex).__name__)
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df[[c for c in df.columns if not c.startswith("_")]]
    return df, counts


def run(max_events: int = config.MAX_EVENTS_PER_RUN, today: Optional[date] = None) -> Dict:
    today = today or datetime.now().date()
    home = config.rd_home()
    c = Client()
    syms, uinfo = universe(c, home, today)
    sp = sorted(set(sp500()) & set(syms)) or syms
    summary: Dict = {"run_date": today.isoformat(), "universe": len(syms), "universe_info": uinfo}

    splits, summary["splits"] = update_splits(c, syms, config.WARMUP_START, today)
    daily = update_daily(c, syms, home, today, splits)
    summary["daily_rows"] = int(len(daily))
    # Hourly bars feed only entry-stage pre_h1/h4 features: S&P names only (the full
    # liquid universe would be ~20M hourly rows); other events get NaN there.
    summary["hourly"] = update_hourly(c, sp, home, today)
    summary["spy"] = update_spy(c, home, today)
    news = update_news(c, sp, home, today)  # Alpaca news before 2026-04 is empty anyway
    summary["news_rows"] = int(len(news))
    summary["news_articles_by_month"] = getattr(update_news, "last_counts", {})
    empty = [m for m, n in summary["news_articles_by_month"].items() if n == 0]
    summary["news_empty_months"] = empty  # a past month with zero articles is a data defect, not quiet news

    ev = eventsmod.detect(daily, news)
    ev = ev[pd.to_datetime(ev["date"]) >= pd.Timestamp(config.DISCOVERY[0])]
    n0 = len(ev)
    ev, dropped = liquid_events(ev, daily, splits)
    summary["liquidity"] = {"events_before": int(n0), "dropped_illiquid": dropped}
    so, summary["spin_offs"] = update_spin_offs(c, list(ev["symbol"].unique()), config.DISCOVERY[0], today)
    ev, summary["spin_offs"]["events_dropped"] = drop_spin_offs(ev, so)
    _write_gz(ev, home / "events.csv.gz")
    summary["events"] = int(len(ev))
    summary["events_by_cat"] = ev["news_cat"].value_counts().to_dict()
    dd = daily.sort_values(["symbol", "date"])
    gaps = (dd["o"] / dd.groupby("symbol")["c"].shift(1) - 1).abs().dropna()
    summary["abs_gap_quantiles"] = {q: round(float(gaps.quantile(q)), 4) for q in (0.5, 0.9, 0.95, 0.99)}

    try:  # rule 7: sector / shares are labels, never the build
        summary["secmeta"] = write_secmeta(sorted(set(sp) | set(ev["symbol"])), home, today)
    except Exception as e:  # noqa: BLE001
        summary["secmeta"] = {"error": f"{type(e).__name__}: {e}"}
    try:
        summary["daily_table"] = write_daily_table(ev, daily, home, splits)
    except Exception as e:  # noqa: BLE001 - rule 7: the entry stage still runs
        summary["daily_table"] = {"error": f"{type(e).__name__}: {e}"}
    try:  # rule 7: the events stage never stops the others
        summary["events_table"] = write_events_table(daily, home, splits)
    except Exception as e:  # noqa: BLE001
        summary["events_table"] = {"error": f"{type(e).__name__}: {e}"}
    try:  # rule 7: the levels stage never stops the gap stages
        summary["levels_table"] = write_levels_table(daily, sp, home)
    except Exception as e:  # noqa: BLE001
        summary["levels_table"] = {"error": f"{type(e).__name__}: {e}"}
    try:  # rule 7: the every-day stage never stops the gap stages
        summary["every_table"] = write_every_table(daily, sp, home, splits)
    except Exception as e:  # noqa: BLE001
        summary["every_table"] = {"error": f"{type(e).__name__}: {e}"}
    try:  # rule 7: the proxy stage never stops the gap stages
        summary["proxy_table"] = write_proxy_table(daily, home)
    except Exception as e:  # noqa: BLE001
        summary["proxy_table"] = {"error": f"{type(e).__name__}: {e}"}
    pev = pd.DataFrame()
    try:  # rule 7: the penny stage never stops the others
        pev, summary["penny"] = penny_stage(c, home, today)
    except Exception as e:  # noqa: BLE001
        summary["penny"] = {"error": f"{type(e).__name__}: {e}"}
    try:  # rule 7: the earnings flag is a label, never the build
        both = pd.concat([ev, pev[["symbol", "date", "prev_date"]]], ignore_index=True) if len(pev) else ev
        summary["earnings"] = write_earnings(both.drop_duplicates(["symbol", "date"]), home, today)
    except Exception as e:  # noqa: BLE001
        summary["earnings"] = {"error": f"{type(e).__name__}: {e}"}
    try:  # rule 7: the scalp stage never stops the gap stages
        summary["scalp_minutes"] = update_scalp_minutes(c, home, today)
        summary["scalp_table"] = write_scalp_table(home)
    except Exception as e:  # noqa: BLE001
        summary["scalp_table"] = {"error": f"{type(e).__name__}: {e}"}
    try:
        summary["control_table"] = write_control_table(ev, daily, home, splits)
    except Exception as e:  # noqa: BLE001 - rule 7: the control is a check, not the build
        summary["control_table"] = {"error": f"{type(e).__name__}: {e}"}
    summary["minute"] = fetch_minutes(c, ev, home, max_events, today)
    summary["option_flow"] = fetch_option_flow(c, ev, home, config.OPTION_FLOW_BUDGET, today)
    feats, fc = build_features(ev, daily, home)
    summary["features"] = fc
    if not feats.empty:
        _write_gz(feats, home / "features_all.csv.gz")
        disc = feats[pd.to_datetime(feats["date"]) <= pd.Timestamp(config.DISCOVERY[1])]
        config.DISCOVERY_FEATURES.parent.mkdir(parents=True, exist_ok=True)
        _write_gz(disc, config.DISCOVERY_FEATURES)
        summary["discovery_rows_committed"] = int(len(disc))
    summary["http_requests"] = c.requests
    summary["feed"] = c.feed
    return summary


def update_splits(c: Client, syms: List[str], start: date, today: date) -> (pd.DataFrame, Dict[str, int]):
    """Split ex-dates for the universe. A failed batch is counted and skipped: its names keep
    adjusted prices for the floor and are re-checked next run (not in SPLITS_APPLIED)."""
    counts = {"attempted": 0, "succeeded": 0, "failed": 0}
    parts = []
    for batch in _chunks(sorted(set(syms)), 100):
        counts["attempted"] += 1
        try:
            parts.append(c.splits(batch, start, today))
            counts["succeeded"] += 1
        except Exception as e:  # noqa: BLE001 - failure isolation, recorded below
            counts["failed"] += 1
            log.warning("split batch failed: %s", type(e).__name__)
    sp = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["symbol", "date", "ratio"])
    counts["splits"] = int(len(sp))
    return sp, counts


def update_spin_offs(c: Client, syms: List[str], start: date, today: date) -> (pd.DataFrame, Dict[str, int]):
    """Spin-off ex-dates for symbols that gapped. A failed batch is counted and skipped:
    its gaps stay in, and the run summary says how many batches failed."""
    counts = {"attempted": 0, "succeeded": 0, "failed": 0}
    parts = []
    for batch in _chunks(sorted(set(syms)), 100):
        counts["attempted"] += 1
        try:
            parts.append(c.spin_offs(batch, start, today))
            counts["succeeded"] += 1
        except Exception as e:  # noqa: BLE001 - failure isolation, recorded below
            counts["failed"] += 1
            log.warning("spin-off batch failed: %s", type(e).__name__)
    so = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=["symbol", "date"])
    return so, counts


def drop_spin_offs(ev: pd.DataFrame, so: pd.DataFrame) -> (pd.DataFrame, int):
    """Drop events on a spin-off ex-date: the parent opens lower by the child's value, which
    split-only bars show as a gap (GE 2024-04-02 -19.9%, FLEX 2024-01-03 -24.6%), and
    events of the child's ticker before it listed."""
    if so.empty:
        return ev, 0
    so_d = pd.to_datetime(so["date"]).dt.normalize()
    key = set(zip(so["symbol"], so_d))
    # The child's ticker: anything before the ex-date is when-issued trading or another
    # security that used the ticker (SNDK 2025-02-18/20 before Sandisk listed 02-24).
    listed = {}
    if "new_symbol" in so.columns:
        for ns, d in zip(so["new_symbol"], so_d):
            if isinstance(ns, str) and ns:
                listed[ns] = max(listed.get(ns, d), d)
    ev_d = pd.to_datetime(ev["date"]).dt.normalize()
    hit = [(s, d) in key or (s in listed and d < listed[s]) for s, d in zip(ev["symbol"], ev_d)]
    hit = pd.Series(hit, index=ev.index)
    return ev[~hit], int(hit.sum())


def write_earnings(ev: pd.DataFrame, home: Path, today: date) -> Dict:
    """earn_8k for every event (earnings.py), from cached EDGAR filings; fetches only with
    config.EDGAR_ON. Writes the committed config.EARNINGS_FILE (symbol, date, earn_8k)."""
    from research_desk import earnings
    if ev.empty or "prev_date" not in ev:
        return {"rows": 0, "reason": "no events with prev_date"}
    out = {}
    if config.EDGAR_ON:
        out["fetch"] = earnings.update(ev, home, today, since=config.DISCOVERY[0] - timedelta(days=31))
    fl = earnings.flag(ev.assign(date=pd.to_datetime(ev["date"]), prev_date=pd.to_datetime(ev["prev_date"])),
                       earnings.load_cached(home, ev["symbol"]))
    if fl["earn_8k"].notna().sum() == 0:
        return {**out, "rows": 0, "reason": "no cached filings"}  # keep the committed file
    config.EARNINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    fl.sort_values(["date", "symbol"]).to_csv(config.EARNINGS_FILE, index=False, date_format="%Y-%m-%d")
    out.update({"rows": int(len(fl)), "earnings": int((fl["earn_8k"] == 1).sum()),
                "unknown_issuer": int(fl["earn_8k"].isna().sum())})
    return out


def apply_earnings(df: pd.DataFrame) -> pd.DataFrame:
    """Add earn_8k from config.EARNINGS_FILE (NaN where absent: unknown, not 'no earnings')."""
    df = df.drop(columns=["earn_8k"], errors="ignore")
    p = config.EARNINGS_FILE
    if df.empty or not p.exists():
        return df.assign(earn_8k=np.nan)
    e = pd.read_csv(p, parse_dates=["date"], keep_default_na=False, na_values=[""])
    e = e.drop_duplicates(["symbol", "date"], keep="last")
    return df.merge(e[["symbol", "date", "earn_8k"]], on=["symbol", "date"], how="left")


def apply_shortint(df: pd.DataFrame) -> pd.DataFrame:
    """Add pre_dtc (days to cover) and pre_si_chg_pct from the latest FINRA short-interest
    row published before the session's 09:30 ET open. NaN where none: unknown."""
    df = df.drop(columns=["pre_dtc", "pre_si_chg_pct"], errors="ignore")
    p = config.SHORTINT_FILE
    if df.empty or not Path(p).exists():
        return df.assign(pre_dtc=np.nan, pre_si_chg_pct=np.nan)
    s = pd.read_csv(p, usecols=["symbol", "accepted_utc", "ev_dtc", "ev_si_chg_pct"])
    s["t"] = pd.to_datetime(s["accepted_utc"], utc=True).dt.tz_localize(None)
    s = s.rename(columns={"ev_dtc": "pre_dtc", "ev_si_chg_pct": "pre_si_chg_pct"}).sort_values("t")
    x = df[["symbol", "date"]].copy()
    x["_i"] = np.arange(len(x))
    opens = (pd.to_datetime(x["date"]) + pd.Timedelta(hours=9, minutes=30)).dt.tz_localize("America/New_York")
    x["t"] = opens.dt.tz_convert("UTC").dt.tz_localize(None)
    m = pd.merge_asof(x.sort_values("t"), s[["symbol", "t", "pre_dtc", "pre_si_chg_pct"]],
                      on="t", by="symbol", allow_exact_matches=False).sort_values("_i")
    out = df.copy()
    out["pre_dtc"] = m["pre_dtc"].to_numpy()
    out["pre_si_chg_pct"] = m["pre_si_chg_pct"].to_numpy()
    return out


def apply_web_tags(df: pd.DataFrame) -> pd.DataFrame:
    """Add web_cat from research_desk/catalysts/web_tags.csv ('unchecked' where absent).

    The loop writes a tag only for news published before the event session's open,
    so web_cat is known at the open like news_cat."""
    df = df.drop(columns=["web_cat"], errors="ignore")
    p = config.WEB_TAGS_FILE
    if df.empty or not p.exists():
        return df.assign(web_cat="unchecked")
    tags = pd.read_csv(p, parse_dates=["date"])[["symbol", "date", "web_cat"]]
    tags = tags.drop_duplicates(["symbol", "date"], keep="last")
    out = df.merge(tags, on=["symbol", "date"], how="left")
    out["web_cat"] = out["web_cat"].fillna("unchecked")
    return out


def load_table(full: bool, stage: str = "entry") -> pd.DataFrame:
    """full=True: every window (CI cache). full=False: committed discovery rows only.
    stage: "entry" (minute features), "bias" (daily table, bias.py) or "scalp" (scalp.py)."""
    if stage == "scalp":
        p = config.rd_home() / config.SCALP_ALL if full else config.SCALP_DISCOVERY
        return pd.read_csv(p, parse_dates=["date"]) if p.exists() else pd.DataFrame()
    if stage == "penny":
        p = config.rd_home() / config.PENNY_ALL if full else config.PENNY_DISCOVERY
        if not p.exists():
            return pd.DataFrame()
        return apply_earnings(apply_web_tags(pd.read_csv(p, parse_dates=["date", "prev_date"],
                                                         keep_default_na=False, na_values=[""])))
    if stage == "events":
        p = config.rd_home() / config.EVENTS_ALL if full else config.EVENTS_DISCOVERY
        return apply_shortint(pd.read_csv(p, parse_dates=["date"])) if p.exists() else pd.DataFrame()
    if stage == "levels":
        p = config.rd_home() / config.LEVELS_ALL if full else config.LEVELS_DISCOVERY
        return pd.read_csv(p, parse_dates=["date"]) if p.exists() else pd.DataFrame()
    if stage == "every":
        p = config.rd_home() / config.EVERY_ALL if full else config.EVERY_DISCOVERY
        if not p.exists():
            return pd.DataFrame()
        from research_desk import everyday  # derived at load: older files lack these columns
        tab = everyday.add_pre_tight(apply_shortint(pd.read_csv(
            p, parse_dates=["date", "prev_date"], keep_default_na=False, na_values=[""])))
        px = config.rd_home() / config.PROXY_ALL if full else config.PROXY_DISCOVERY
        proxy = pd.read_csv(px, usecols=["symbol", "date", "prev_c"], parse_dates=["date"]) if px.exists() else None
        tab = everyday.add_spy_ret(everyday.add_price_structure(tab), proxy)
        # report dates from the table's own earn_8k (every session is a row, so it is complete);
        # catalysts/earnings_8k.csv holds only gap-event days and misses most reports (AAPL 2024-08/10)
        sess = pd.DatetimeIndex(sorted(set(tab["date"]) | (set(proxy["date"]) if proxy is not None else set())))
        if "earn_8k" not in tab.columns:  # unknown, not "no reports"
            return tab.assign(pre_earn_k=np.nan, pre_earn_n=np.nan, pre_earn_conf_k=np.nan, pre_earn_pred_k=np.nan)
        rep = tab.loc[tab["earn_8k"] == 1, ["symbol", "date"]]
        tab = everyday.add_known_earnings(everyday.add_expected_earnings(tab, rep, sess), rep, sess)
        # PREK-P: predicted report dates projected from past SCHEDULED reports (earnings_202.csv, 2022 on)
        p202 = config.PKG_DIR / "catalysts" / "earnings_202.csv"
        if not p202.exists():
            return tab.assign(pre_earn_pred_k=np.nan)
        r202 = pd.read_csv(p202, usecols=["symbol", "date", "when", "scheduled"], parse_dates=["date"])
        return everyday.add_predicted_earnings(tab, r202, sess)
    if stage == "proxy":
        p = config.rd_home() / config.PROXY_ALL if full else config.PROXY_DISCOVERY
        return pd.read_csv(p, parse_dates=["date", "prev_date"]) if p.exists() else pd.DataFrame()
    if stage == "bias":
        p = config.rd_home() / config.DAILY_ALL if full else config.DAILY_DISCOVERY
    else:
        p = config.rd_home() / "features_all.csv.gz" if full else config.DISCOVERY_FEATURES
    if not p.exists():
        return pd.DataFrame()
    df = pd.read_csv(p, parse_dates=["date", "prev_date"])
    return apply_shortint(apply_earnings(apply_web_tags(df)))
