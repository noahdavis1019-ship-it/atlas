"""Events stage: SEC-filing catalysts (event desk flag tables) joined to daily bars.

Each research_desk/catalysts/ev_<family>.csv has symbol, accepted_utc, family and ev_*
features known at acceptance. Entry is the regular open of the first session that starts after
acceptance (accepted before 09:30 ET: that day's open). Outcomes come from bias.build_daily_table:
entry-day close (eod) and closes 1/2/5/10/20 sessions on, raw and SPY-adjusted, under decision
"evopen". The tree then tests every family long and short and splits on ev_*/pre_* features.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable, List, Optional

import numpy as np
import pandas as pd

from research_desk import bias, config

OPEN_MIN_ET = 9 * 60 + 30
HOLDS = ("eod", "d1", "d2", "d5", "d10")


# The event desk's tables (edgar_events.py). Tables with only a filing date get a 21:00 UTC
# stamp (after the 16:00 ET close in both EST and EDT), so entry is the next session's open:
# the filing could have landed any time that day.
TABLES = {"form4_buys.csv": "form4_buys", "sc13d_first.csv": "sc13d_first",
          "offerings_424b.csv": "offerings_424b", "nt_filings.csv": "nt_filings"}
ITEM_COLS = {"item_502": "8k_502", "item_101": "8k_101", "item_801": "8k_801"}
KEEP = ("symbol", "accepted_utc", "family")


def _prefix(df: pd.DataFrame) -> pd.DataFrame:
    return df.rename(columns={c: f"ev_{c}" for c in df.columns if c not in KEEP and not c.startswith("ev_")})


def load_flags(folder: Path = None) -> pd.DataFrame:
    folder = Path(folder or config.PKG_DIR / "catalysts")
    parts = []
    for name, fam in TABLES.items():
        p = folder / name
        if p.exists():
            t = pd.read_csv(p)
            t["accepted_utc"] = pd.to_datetime(t.pop("filed")).dt.strftime("%Y-%m-%dT21:00:00Z")
            t["family"] = fam
            parts.append(_prefix(t.drop(columns=["forms"], errors="ignore")))
    p = folder / "items_8k.csv"
    if p.exists():
        t = pd.read_csv(p).drop(columns=["filed"], errors="ignore")
        for col, fam in ITEM_COLS.items():
            if col in t.columns:
                x = t[t[col] == 1][["symbol", "accepted_utc"]].copy()
                x["family"] = fam
                parts.append(x)
    for p in sorted(folder.glob("ev_*.csv")):
        t = _prefix(pd.read_csv(p))
        if "ev_item_502" in t.columns:  # one 8-K row can carry several items: one family each
            for col, fam in (("ev_item_502", "8k_502"), ("ev_item_101", "8k_101"), ("ev_item_801", "8k_801")):
                x = t[t[col] == 1][["symbol", "accepted_utc"]].copy()
                x["family"] = fam
                parts.append(x)
        else:
            parts.append(t)
    parts = [p for p in parts if len(p)]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def entry_sessions(flags: pd.DataFrame, daily: pd.DataFrame) -> pd.Series:
    """First session date whose open comes after acceptance, per flag row (NaT if none)."""
    et = pd.to_datetime(flags["accepted_utc"], utc=True).dt.tz_convert("America/New_York")
    mins = et.dt.hour * 60 + et.dt.minute
    day = et.dt.tz_localize(None).dt.normalize()
    first = day + pd.to_timedelta((mins >= OPEN_MIN_ET).astype(int), unit="D")  # earliest eligible date
    out = pd.Series(pd.NaT, index=flags.index, dtype="datetime64[ns]")
    sess = {s: np.sort(pd.to_datetime(g["date"]).to_numpy()) for s, g in daily.groupby("symbol")}
    for s, idx in flags.groupby("symbol").groups.items():
        dts = sess.get(s)
        if dts is None or not len(dts):
            continue
        want = first.loc[idx].to_numpy(dtype="datetime64[ns]")
        pos = np.searchsorted(dts, want)
        ok = pos < len(dts)
        vals = np.where(ok, dts[np.minimum(pos, len(dts) - 1)], np.datetime64("NaT"))
        out.loc[idx] = vals
    return out


# Data guards (head of desk 2026-12-18, after WW 2025-06-25 prev_c $0.25 -> +15,745% d10, and
# split artifacts in DFNS / HOLO). PRICE_MIN: the $5 floor of the gap stages and the
# options-tradeable universe, on the prior close as it traded (unadjusted for later splits).
# JUMP_RATIO: a prior close more than 3x (or under 1/3) the close 5 sessions earlier is a
# reverse split, a relisting or a bad print, not a tradeable price history; real 5-session
# moves of that size in $5+ names are rare enough that dropping them costs little.
# SPLIT_GUARD_SESSIONS: any Alpaca split within 10 sessions of the entry session, either way.
JUMP_RATIO = 3.0
JUMP_LOOKBACK = 5
SPLIT_GUARD_SESSIONS = 10


def guard(f: pd.DataFrame, daily: pd.DataFrame, splits: Optional[pd.DataFrame] = None):
    """Drop rows under the price floor, with a >3x prior-close jump, or near a split.
    f needs symbol, date (entry session), prev_c. Returns (kept, dropped counts by reason)."""
    from research_desk import build  # local: build imports this module
    d = daily.sort_values(["symbol", "date"])
    lag = d.assign(_c_lag=d.groupby("symbol")["c"].shift(1 + JUMP_LOOKBACK))[["symbol", "date", "_c_lag"]]
    x = f.merge(lag, on=["symbol", "date"], how="left")
    floor = build.raw_prev_close(x, splits) >= config.PRICE_MIN
    r = x["prev_c"] / x["_c_lag"]
    jump = (r > JUMP_RATIO) | (r < 1 / JUMP_RATIO)
    near = pd.Series(False, index=x.index)
    if splits is not None and not splits.empty:
        sess = {s: np.sort(pd.to_datetime(g["date"]).to_numpy()) for s, g in d.groupby("symbol")}
        for sym, ex in zip(splits["symbol"], pd.to_datetime(splits["date"]).dt.normalize()):
            dts = sess.get(sym)
            rows = x.index[x["symbol"] == sym]
            if dts is None or not len(rows):
                continue
            k_ex = np.searchsorted(dts, np.datetime64(ex))
            k_ev = np.searchsorted(dts, pd.to_datetime(x.loc[rows, "date"]).to_numpy())
            near.loc[rows] |= np.abs(k_ev - k_ex) <= SPLIT_GUARD_SESSIONS
    ok = floor & ~jump & ~near
    counts = {"below_price_min": int((~floor).sum()), "prev_close_jump": int((floor & jump).sum()),
              "near_split": int((floor & ~jump & near).sum())}
    return f[ok.to_numpy()], counts


def build_events_table(flags: pd.DataFrame, daily: pd.DataFrame, spy_close: Optional[pd.Series],
                       spy_open: Optional[pd.Series] = None, splits: Optional[pd.DataFrame] = None,
                       dropped: Optional[dict] = None) -> pd.DataFrame:
    if flags.empty:
        return pd.DataFrame()
    f = flags.copy()
    f["date"] = entry_sessions(f, daily)
    f = f.dropna(subset=["date"])
    d = daily.sort_values(["symbol", "date"])
    prev = d.assign(prev_c=d.groupby("symbol")["c"].shift())[["symbol", "date", "o", "prev_c"]]
    f = f.merge(prev, on=["symbol", "date"], how="left").rename(columns={"o": "open"})
    f, counts = guard(f, d, splits)
    if dropped is not None:
        dropped.update(counts)
    if f.empty:
        return pd.DataFrame()
    f["gap_pct"] = f["open"] / f["prev_c"] - 1
    f["gap_dir"] = 1  # side is set by the seed (long / short), not by the gap
    tab = bias.build_daily_table(f, d, spy_close, spy_open)
    tab = tab.drop(columns=[c for c in tab.columns if "dclose" in c])
    tab = tab.rename(columns={c: c.replace("_dopen_", "_evopen_") for c in tab.columns})
    tab["pre_gap_pct"] = tab["gap_pct"]  # known at the entry open
    return tab


def seeds(families: Optional[Iterable[str]] = None) -> List[dict]:
    if families is None:
        p = config.EVENTS_DISCOVERY
        families = sorted(pd.read_csv(p, usecols=["family"])["family"].unique()) if p.exists() else []
    out = []
    for fam in families:
        for h in HOLDS:
            for side, tag in (("long", "L"), ("short", "S")):
                out.append({"id": f"E-{fam}-{h}-{tag}", "filter": f"family == '{fam}'", "side": side,
                            "decision": "evopen", "hold": h,
                            "rationale": f"SEC catalyst {fam}: {side} at the first open after the "
                                         f"filing is accepted, exit {h}. Splits on ev_* (filing "
                                         "details) and pre_* (trend, volatility, gap)."})
    return out
