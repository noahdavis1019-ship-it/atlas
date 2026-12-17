"""Futures-proxy stage: daily bias on the ETFs that track futures contracts, every session.

Noah (2026-12-17): "swing trades ... focused on futures". Alpaca has no futures data, so the
desk studies the tracking ETF (config.FUTURES_PROXY) and QC confirms on the contract. Spec
from the swing/macro desk (2026-12-17):
- one row per session per proxy, not only 3% gaps: a 3% gap on SPY or TLT is a crash day,
  so the gap is measured in ATR (pre_gap_atr) and small gaps are the control;
- raw outcomes (no SPY/beta adjustment: GLD, TLT, UNG are not equity beta);
- costs per row from the mapped contract (config.FUTURES_COST_BPS), not the 10 bps stock figure.
Same decisions, holds, features naming and tree code as bias.py.
"""
from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from research_desk import bias, config

GROUP = {"SPY": "index", "QQQ": "index", "IWM": "index", "DIA": "index",
         "GLD": "metal", "SLV": "metal", "USO": "energy", "UNG": "energy", "TLT": "rates"}
RV_SHORT, RV_LONG = 5, 20   # a week vs a month of daily realized vol
CORR_DAYS = 60              # a quarter: long enough for a stable correlation
HI_LO_DAYS, HI_LO_MIN = 252, 120  # a year, and at least half of one (same as pre_dist_hi252)


def sessions(daily: pd.DataFrame) -> pd.DataFrame:
    """Every session after a proxy's first: the event-shaped rows bias.build_daily_table takes."""
    d = daily[daily["symbol"].isin(GROUP)].sort_values(["symbol", "date"]).copy()
    g = d.groupby("symbol", sort=False)
    d["prev_c"] = g["c"].shift()
    d["prev_date"] = g["date"].shift()
    d = d.dropna(subset=["prev_c"])
    d["open"] = d["o"]
    d["gap_pct"] = d["open"] / d["prev_c"] - 1
    d["gap_dir"] = np.sign(d["gap_pct"]).astype(int)
    return d[["symbol", "date", "prev_date", "prev_c", "open", "gap_pct", "gap_dir"]].reset_index(drop=True)


def _extra_pre(daily: pd.DataFrame) -> pd.DataFrame:
    d = daily[daily["symbol"].isin(GROUP)].sort_values(["symbol", "date"]).copy()
    spy = d[d["symbol"] == "SPY"].set_index("date")["c"]
    spy_r = spy.pct_change()
    out = []
    for s, x in d.groupby("symbol", sort=False):
        c, l = x["c"], x["l"]
        r = c.pct_change()
        f = pd.DataFrame({"symbol": s, "date": x["date"].to_numpy()})
        f["pre_ret1"] = r.shift().to_numpy()
        f["pre_dist_lo252"] = (c / l.rolling(HI_LO_DAYS, min_periods=HI_LO_MIN).min() - 1).shift().to_numpy()
        lr = np.log(c).diff()
        f["pre_rv5_vs_rv20"] = (lr.rolling(RV_SHORT).std() / lr.rolling(RV_LONG).std()).shift().to_numpy()
        m = x["date"].map(spy_r)
        f["pre_corr_spy60"] = r.rolling(CORR_DAYS, min_periods=CORR_DAYS // 2).corr(m).shift().to_numpy()
        out.append(f)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def build_proxy_table(daily: pd.DataFrame, spy_close: Optional[pd.Series] = None) -> pd.DataFrame:
    ev = sessions(daily)
    if ev.empty:
        return ev
    if spy_close is None:
        sp = daily[daily["symbol"] == "SPY"]
        spy_close = sp.set_index("date")["c"].sort_index() if len(sp) else None
    tab = bias.build_daily_table(ev, daily[daily["symbol"].isin(GROUP)], spy_close, None)
    tab = tab.drop(columns=[c for c in tab.columns if c.startswith("xout_")])
    tab = tab.merge(_extra_pre(daily), on=["symbol", "date"], how="left")
    gaps = ev.pivot_table(index="date", columns="symbol", values="gap_pct")
    spy_g = gaps["SPY"] if "SPY" in gaps else pd.Series(dtype=float)
    qqq_g = gaps["QQQ"] if "QQQ" in gaps else pd.Series(dtype=float)
    tab["pre_spy_gap"] = np.where(tab["symbol"] == "SPY", tab["date"].map(qqq_g), tab["date"].map(spy_g))
    tab["pre_dow"] = pd.to_datetime(tab["date"]).dt.dayofweek
    tab["pre_group"] = tab["symbol"].map(GROUP)
    tab["cost_bps"] = tab["symbol"].map(config.FUTURES_COST_BPS)
    return tab


def seeds():
    out = []
    for dec, holds in bias.HOLDS.items():
        for h in holds:
            out.append({"id": f"P-{dec}-{h}", "filter": "True", "side": "with_gap", "decision": dec,
                        "hold": h, "rationale": f"Baseline futures-proxy bias: every session of the "
                        f"9 proxies, enter at the {dec[1:]}, exit {h}, with the overnight gap. Splits "
                        "(gap in ATR, group, trend, vol regime, SPY gap) look for a consistent edge."})
    return out
