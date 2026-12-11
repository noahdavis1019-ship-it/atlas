"""Option flow around a gap: call vs put volume (Noah's confluence, 2026-12-10: "a +5% gap
with more calls than puts, then enter on a retracement").

Two looks, each known before the decision that may use it:
  prev  : the session before the gap, whole day   -> pre_  columns (known at the open)
  or15  : 09:30-09:44 bars of the gap session    -> or15_ columns (known at 09:45)

Contracts: every call and put expiring within OPTION_EXP_DAYS with a strike within
OPTION_STRIKE_BAND of the prior close. Far strikes and long dates carry little of the
day's speculative flow and would multiply the requests.
"""
from __future__ import annotations

import math
from typing import Dict, Optional

import pandas as pd

from research_desk import config

NY = "America/New_York"


def _chunks(xs, n):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def contracts(c, symbol: str, day: pd.Timestamp, ref_px: float) -> pd.DataFrame:
    """Contracts listed for the event: expired ones (inactive) plus any still open (active)."""
    lo, hi = ref_px * (1 - config.OPTION_STRIKE_BAND), ref_px * (1 + config.OPTION_STRIKE_BAND)
    end = day + pd.Timedelta(days=config.OPTION_EXP_DAYS)
    parts = [c.option_contracts(symbol, day, end, round(lo, 2), round(hi, 2), st) for st in ("inactive", "active")]
    df = pd.concat([p for p in parts if len(p)], ignore_index=True) if any(len(p) for p in parts) else parts[0]
    return df.drop_duplicates("symbol").reset_index(drop=True)


def flow(c, symbol: str, day, prev_day, ref_px: float) -> Dict:
    """Raw call/put volume for one event. Keys: contracts, prev_call_v, prev_put_v,
    or15_call_v, or15_put_v."""
    day, prev_day = pd.Timestamp(day).normalize(), pd.Timestamp(prev_day).normalize()
    k = contracts(c, symbol, day, ref_px)
    out = {"contracts": int(len(k))}
    if k.empty:
        return out
    kind = dict(zip(k["symbol"], k["type"]))
    syms = list(k["symbol"])
    prev_parts, or15_parts = [], []
    o_start = day.tz_localize(NY) + pd.Timedelta(hours=9, minutes=30)
    o_end = o_start + pd.Timedelta(minutes=15)
    for batch in _chunks(syms, config.OPTION_SYMBOLS_PER_REQUEST):
        prev_parts.append(c.option_bars(batch, "1Day", prev_day.tz_localize(NY),
                                        prev_day.tz_localize(NY) + pd.Timedelta(hours=23)))
        or15_parts.append(c.option_bars(batch, "1Min", o_start, o_end))

    def vol(parts, last: Optional[pd.Timestamp]) -> Dict[str, float]:
        df = pd.concat([p for p in parts if len(p)], ignore_index=True) if any(len(p) for p in parts) else None
        v = {"call": 0.0, "put": 0.0}
        if df is None:
            return v
        if last is not None:  # minute bars stamped 09:30..09:44 are known at 09:45
            df = df[pd.to_datetime(df["t"]) < last]
        for s, x in zip(df["symbol"], df["v"]):
            if s in kind:
                v[kind[s]] += float(x)
        return v

    pv, ov = vol(prev_parts, None), vol(or15_parts, o_end)
    out.update({"prev_call_v": pv["call"], "prev_put_v": pv["put"],
                "or15_call_v": ov["call"], "or15_put_v": ov["put"]})
    return out


def features(raw: Optional[Dict], gap_dir: int) -> Dict[str, float]:
    """pre_opt_cp_prev   log((calls+1)/(puts+1)) the session before; >0 = call-heavy
    or15_opt_cp        same for the first 15 minutes of the gap session
    or15_opt_cp_with_gap  or15_opt_cp signed by the gap: >0 = options agree with the gap
    or15_opt_vol_rel   first-15-minute option volume / previous whole-day option volume
    NaN when there is no flow file, no listed contracts, or no volume in the window
    (not zero: unknown is not quiet)."""
    nan = float("nan")
    keys = ("pre_opt_cp_prev", "or15_opt_cp", "or15_opt_cp_with_gap", "or15_opt_vol_rel")
    if not raw or not raw.get("contracts") or "or15_call_v" not in raw:
        return {k: nan for k in keys}
    pc, pp, oc, op = raw["prev_call_v"], raw["prev_put_v"], raw["or15_call_v"], raw["or15_put_v"]
    # Zero calls AND zero puts on an S&P 500 name is a hole in the data (Alpaca's early
    # history: 23% of Feb-2024 events, AAPL 2024-02-02 included), not a balanced book.
    prev_total, or15_total = pc + pp, oc + op
    cp = math.log((oc + 1) / (op + 1)) if or15_total > 0 else nan
    return {"pre_opt_cp_prev": math.log((pc + 1) / (pp + 1)) if prev_total > 0 else nan,
            "or15_opt_cp": cp,
            "or15_opt_cp_with_gap": cp * (gap_dir if gap_dir else 1),
            "or15_opt_vol_rel": or15_total / prev_total if prev_total > 0 and or15_total > 0 else nan}
