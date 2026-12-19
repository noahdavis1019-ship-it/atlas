"""Shared option-positioning and auction levels: one definition for the event desk and the
intraday desk (agreed 2026-12-19; reports/strategy_drafts/0DTE-preregistration.md, v2).

Pure functions of a chain SNAPSHOT and a spot price, with no QC, pandas or network imports, so
a QuantConnect algorithm can upload this file next to main.py and import it. A caller fixes the
snapshot once, for example from 09:30 open interest and prior-close implied vols, then asks
about any live spot without recomputing IVs.

A snapshot is a list of dicts:
    right   "C" or "P"
    strike  float
    t       years to expiry (any convention: gamma x S x vol x sqrt(t) is set by the price)
    iv      implied vol solved once from a mid price (see implied_vol)
    oi      open interest known at decision time (QC: the prior day's figure, held at 09:30)
    days    calendar days to expiry (for the 7-day universe)

Sign convention: customers long options, dealers short. Calls count +, puts count -. This
is the usual assumption, not an observed position.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Sequence, Tuple

GEX_MAX_DAYS = 7          # expiries counted in net GEX: most gamma sits in the front week
GEX_BAND = 0.05           # strikes within +/- 5% of spot; a truncation, written down
FLIP_STEP = 0.001         # gamma-flip search grid: 0.1% of spot
VA_BIN_PCT = 0.0005       # value-area bin width: 0.05% of the prior close (~$0.25 for SPY)
VA_SHARE = 0.70           # value area holds 70% of the session's volume


def _ncdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _npdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)


def _d1(s, k, t, vol):
    return (math.log(s / k) + 0.5 * vol * vol * t) / (vol * math.sqrt(t))


def bs_price(right: str, s: float, k: float, t: float, vol: float) -> float:
    """Black-Scholes, rate 0."""
    if vol <= 0 or t <= 0:
        return max(s - k, 0.0) if right == "C" else max(k - s, 0.0)
    d1 = _d1(s, k, t, vol)
    c = s * _ncdf(d1) - k * _ncdf(d1 - vol * math.sqrt(t))
    return c if right == "C" else c - s + k


def bs_delta(right: str, s: float, k: float, t: float, vol: float) -> float:
    d1 = _d1(s, k, t, vol)
    return _ncdf(d1) if right == "C" else _ncdf(d1) - 1


def bs_gamma(s: float, k: float, t: float, vol: float) -> float:
    if vol <= 0 or t <= 0:
        return 0.0
    return _npdf(_d1(s, k, t, vol)) / (s * vol * math.sqrt(t))


def implied_vol(price: float, right: str, s: float, k: float, t: float) -> Optional[float]:
    """Bisection. None when the price is at or below intrinsic, where no vol fits."""
    intr = max(s - k, 0.0) if right == "C" else max(k - s, 0.0)
    if t <= 0 or price <= intr + 1e-9:
        return None
    lo, hi = 1e-4, 20.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if bs_price(right, s, k, t, mid) > price:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def gex_universe(chain: Sequence[Dict], spot: float, max_days: int = GEX_MAX_DAYS,
                 band: float = GEX_BAND) -> List[Dict]:
    """Contracts that count toward net GEX: expiry within max_days, strike within +/- band."""
    return [c for c in chain if c["days"] <= max_days and abs(c["strike"] / spot - 1) <= band + 1e-12]


def net_gex(chain: Sequence[Dict], spot: float) -> float:
    """Dealer dollar gamma per 1% move: sum of OI x gamma x 100 x S^2 x 0.01, calls +, puts -.
    The chain is used as given; filter it with gex_universe first."""
    tot = 0.0
    for c in chain:
        if not c.get("iv") or not c.get("oi"):
            continue
        g = bs_gamma(spot, c["strike"], c["t"], c["iv"])
        tot += (1 if c["right"] == "C" else -1) * c["oi"] * g * 100 * spot * spot * 0.01
    return tot


def gex_regime(chain: Sequence[Dict], spot: float) -> int:
    g = net_gex(chain, spot)
    return 1 if g > 0 else (-1 if g < 0 else 0)


def gamma_flip(chain: Sequence[Dict], spot: float, band: float = GEX_BAND,
               step: float = FLIP_STEP) -> Optional[float]:
    """The level nearest spot, within +/- band, where net GEX (each contract's IV held) changes
    sign. Interpolated linearly between grid points. None when there is no crossing."""
    n = int(round(band / step))
    grid = [spot * (1 + i * step) for i in range(-n, n + 1)]
    vals = [net_gex(chain, x) for x in grid]
    best = None
    for (x0, v0), (x1, v1) in zip(zip(grid, vals), zip(grid[1:], vals[1:])):
        if v0 == 0 or (v0 < 0) != (v1 < 0):
            x = x0 if v0 == 0 else x0 + (x1 - x0) * (-v0) / (v1 - v0)
            if best is None or abs(x - spot) < abs(best - spot):
                best = x
    return best


def max_oi_strike(chain: Sequence[Dict], spot: float) -> Optional[float]:
    """The strike with the largest call + put OI. A tie goes to the strike nearest spot.
    Pass the contracts of one expiry, e.g. the contracts expiring today."""
    oi: Dict[float, float] = {}
    for c in chain:
        oi[c["strike"]] = oi.get(c["strike"], 0.0) + (c.get("oi") or 0.0)
    if not oi:
        return None
    return max(oi, key=lambda k: (oi[k], -abs(k - spot)))


def walls(chain: Sequence[Dict], spot: float) -> Tuple[Optional[float], Optional[float]]:
    """(call wall, put wall): the call strike above spot with the largest call OI, and the put
    strike below spot with the largest put OI. A tie goes to the strike nearest spot."""
    def pick(right, side):
        xs = [(c.get("oi") or 0.0, -abs(c["strike"] - spot), c["strike"]) for c in chain
              if c["right"] == right and side(c["strike"])]
        xs = [x for x in xs if x[0] > 0]
        return max(xs)[2] if xs else None
    return pick("C", lambda k: k > spot), pick("P", lambda k: k < spot)


def value_area(bars: Sequence[Tuple[float, float, float, float]], prior_close: float,
               bin_pct: float = VA_BIN_PCT, share: float = VA_SHARE) -> Optional[Dict]:
    """Volume profile of one session's 1-minute bars (h, l, c, volume).

    Each bar's volume goes to the bin holding (h + l + c) / 3. Bin width = bin_pct x prior_close.
    The POC is the largest bin; a tie goes to the lower price. The value area grows from the POC
    one bin at a time, adding the larger adjacent bin (a tie adds the upper one), until it holds
    >= share of the volume. VAH and VAL are its outer edges.
    hvn / lvn are the centres of bins strictly above / below both neighbours, counting empty bins
    between the session's low and high bins."""
    w = prior_close * bin_pct
    vol: Dict[int, float] = {}
    for h, l, c, v in bars:
        if v and v > 0:
            i = math.floor(((h + l + c) / 3) / w)
            vol[i] = vol.get(i, 0.0) + v
    if not vol:
        return None
    lo_i, hi_i = min(vol), max(vol)
    prof = [vol.get(i, 0.0) for i in range(lo_i, hi_i + 1)]
    total = sum(prof)
    p = max(range(len(prof)), key=lambda j: (prof[j], -j))
    a = b = p
    got = prof[p]
    while got < share * total - 1e-12 and (a > 0 or b < len(prof) - 1):
        up = prof[b + 1] if b < len(prof) - 1 else -1.0
        dn = prof[a - 1] if a > 0 else -1.0
        if up >= dn:
            b += 1
            got += up
        else:
            a -= 1
            got += dn
    centre = lambda j: (lo_i + j + 0.5) * w  # noqa: E731
    hvn = [centre(j) for j in range(1, len(prof) - 1) if prof[j] > prof[j - 1] and prof[j] > prof[j + 1]]
    lvn = [centre(j) for j in range(1, len(prof) - 1) if prof[j] < prof[j - 1] and prof[j] < prof[j + 1]]
    return {"width": w, "poc": centre(p), "val": (lo_i + a) * w, "vah": (lo_i + b + 1) * w,
            "hvn": hvn, "lvn": lvn, "volume": total}


GAMMA_FLAG = 0.02         # a session whose snapshot gamma misses QC's by > 2% is flagged


def gamma_quality(rows: Sequence[Dict], spot: float, n: int = 20) -> Optional[float]:
    """Median |bs_gamma(spot, strike, t, iv) / qc_gamma - 1| over the n contracts nearest spot.
    rows: dicts with strike, t, iv, qc_gamma (QC's published gamma). A session above GAMMA_FLAG
    is flagged and kept out of GEX-conditioned cells (0DTE pre-registration, item 6)."""
    ok = [r for r in rows if r.get("iv") and r.get("qc_gamma") and r["qc_gamma"] > 0 and r["t"] > 0]
    near = sorted(ok, key=lambda r: abs(r["strike"] - spot))[:n]
    if not near:
        return None
    errs = sorted(abs(bs_gamma(spot, r["strike"], r["t"], r["iv"]) / r["qc_gamma"] - 1) for r in near)
    m = len(errs)
    return errs[m // 2] if m % 2 else (errs[m // 2 - 1] + errs[m // 2]) / 2
