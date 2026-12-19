# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: SPY 0DTE short-premium test
# (reports/strategy_drafts/0DTE-preregistration.md, 2026-12-19). Every number below is fixed there.
# Structures on SPY options expiring the same day, entered at 10:00 / 12:00 / 14:00 ET:
#   IFLY short iron butterfly: short ATM call + put, long wings +/- $5
#   IC1  short iron condor: shorts nearest spot +/- 1.0 x IM, long wings $3 beyond
#   ICD  short iron condor: shorts nearest delta +/-0.15 (Black-Scholes on the mid), wings $3 beyond
#   BWB  put broken-wing butterfly: 2 short puts nearest spot - 0.5 x IM, long +$2 and -$4
#   (IM = ATM straddle mid at entry, in dollars)
# Exits: T = hold to 15:55; PS = 50% of the mid credit taken / cost to close >= 2x the mid credit,
# else 15:55. Marks at mid each minute; an exit trades that minute's quotes at the fill level.
# Fills f in (0, 0.10, 0.25): buy mid + f x spread, sell mid - f x spread, every leg, both ways;
# $0.65/contract/side. The bar is read at f = 0.10. Skip if any leg has no bid/ask or a spread
# > $0.05 at entry, or the mid credit <= 0. Returns: P&L / max risk (1-lot, from the expiry payoff).
# Macro event days (CPI/NFP/PCE/FOMC, catalysts/macro_calendar.csv) are flagged, kept out of cells.
# Windows: 2023 pre-check (sets the conditioning medians), discovery 2024-01-02..2025-06-30; ENDS
# 2025-06-30 (validation / holdout never read). Cells and per-trade rows are LOGGED (run_qc saves
# the log); runtime statistics carry the primary cell only (QC keeps ~50 keys of <= 200 chars).
# Research only: runs on QuantConnect, never on the Atlas account.
try:
    from AlgorithmImports import *
except ImportError:  # local tests import the pure functions below
    QCAlgorithm = object
    from datetime import date, datetime, timedelta
import math
import statistics

EVENTS = "20230106nfp;20230112cpi;20230127pce;20230201fomc;20230203nfp;20230214cpi;20230224pce;20230310nfp;20230314cpi;20230322fomc;20230331pce;20230407nfp;20230412cpi;20230428pce;20230503fomc;20230505nfp;20230510cpi;20230526pce;20230602nfp;20230613cpi;20230614fomc;20230630pce;20230707nfp;20230712cpi;20230726fomc;20230728pce;20230804nfp;20230810cpi;20230831pce;20230901nfp;20230913cpi;20230920fomc;20230929pce;20231006nfp;20231012cpi;20231027pce;20231101fomc;20231103nfp;20231114cpi;20231130pce;20231208nfp;20231212cpi;20231213fomc;20231222pce;20240105nfp;20240111cpi;20240126pce;20240131fomc;20240202nfp;20240213cpi;20240229pce;20240308nfp;20240312cpi;20240320fomc;20240329pce;20240405nfp;20240410cpi;20240426pce;20240501fomc;20240503nfp;20240515cpi;20240531pce;20240607nfp;20240612cpi;20240612fomc;20240628pce;20240705nfp;20240711cpi;20240726pce;20240731fomc;20240802nfp;20240814cpi;20240830pce;20240906nfp;20240911cpi;20240918fomc;20240927pce;20241004nfp;20241010cpi;20241031pce;20241101nfp;20241107fomc;20241113cpi;20241127pce;20241206nfp;20241211cpi;20241218fomc;20241220pce;20250110nfp;20250115cpi;20250129fomc;20250131pce;20250207nfp;20250212cpi;20250228pce;20250307nfp;20250312cpi;20250319fomc;20250328pce;20250404nfp;20250410cpi;20250430pce;20250502nfp;20250507fomc;20250513cpi;20250530pce;20250606nfp;20250611cpi;20250618fomc;20250627pce"

ENTRIES = ((10, 0), (12, 0), (14, 0))
EXIT_HM = (15, 55)
FILLS = (0.0, 0.10, 0.25)
BAR_FILL = 1                  # index of f = 0.10
COMM = 0.65 / 100             # per share, per contract, per side
MAX_LEG_SPREAD = 0.05         # $; SPY 0DTE near-money quotes are usually $0.01-0.02 wide
BAND = 20                     # subscribe strikes within spot +/- $20 (covers every leg below)
IFLY_W, IC_W = 5, 3
IC_MULT, DELTA = 1.0, 0.15
BWB_OFF, BWB_UP, BWB_DN = 0.5, 2, 4
TARGET, STOP = 0.5, 2.0
# Per-trade rows logged: QC keeps ~100 KB of log (run 50528884619 kept 594 of 5154 rows), so
# only the primary structure's discovery rows are logged (diagnostic; the cells use every row).
ROW_FILTER = ("IFLY", 1400, date(2024, 1, 2))
STRUCTS = ("IFLY", "IC1", "ICD", "BWB")
PRIMARY = ("IFLY", 1400, "T")
PRE = (date(2023, 1, 1), date(2023, 12, 31))
DISC = (date(2024, 1, 2), date(2025, 6, 30))
CRASH = (date(2025, 3, 1), date(2025, 4, 30))
H1_END = date(2024, 9, 30)


# ------------------------------------------------------------------ pure functions (tested locally)
def px(bid, ask, side, f):
    """Fill price: side +1 buys at mid + f x spread, side -1 sells at mid - f x spread."""
    return (bid + ask) / 2 + side * f * (ask - bid)


def open_credit(legs, quotes, f):
    """legs: [(qty, right, strike)], qty < 0 short. quotes: {(right, strike): (bid, ask)}.
    Cash received to open (per share), before commission."""
    return sum(-q * px(*quotes[(r, k)], 1 if q > 0 else -1, f) for q, r, k in legs)


def close_cash(legs, quotes, f):
    """Cash received to close (negative = paid), per share, before commission."""
    return sum(q * px(*quotes[(r, k)], -1 if q > 0 else 1, f) for q, r, k in legs)


def mid_cost(legs, quotes):
    """Cost to close at mid (per share): what the stop and the target are compared with."""
    return -sum(q * (quotes[(r, k)][0] + quotes[(r, k)][1]) / 2 for q, r, k in legs)


def commission(legs):
    return sum(abs(q) for q, _, _ in legs) * COMM


def intrinsic(right, k, s):
    return max(s - k, 0.0) if right == "C" else max(k - s, 0.0)


def max_risk(legs, credit):
    """Largest loss at expiry (per share) for a position opened for `credit`; the payoff is
    piecewise linear, so checking every strike and both far ends is exact."""
    ks = sorted({k for _, _, k in legs})
    grid = [0.0] + ks + [ks[-1] + 1000.0]
    return -min(credit + sum(q * intrinsic(r, k, s) for q, r, k in legs) for s in grid)


def nearest(ks, target, spot):
    """Strike nearest target; a tie goes to the strike farther from spot (pre-registered)."""
    return min(ks, key=lambda k: (abs(k - target), -abs(k - spot)))


def structure(name, ks, spot, im, deltas=None):
    """Legs of a pre-registered structure, or None when a strike is missing.
    deltas: {(right, strike): delta} for ICD."""
    ks = sorted(ks)
    have = set(ks)
    if name == "IFLY":
        k0 = nearest(ks, spot, spot)
        legs = [(-1, "C", k0), (-1, "P", k0), (1, "C", k0 + IFLY_W), (1, "P", k0 - IFLY_W)]
    elif name in ("IC1", "ICD"):
        if name == "IC1":
            kc, kp = nearest(ks, spot + IC_MULT * im, spot), nearest(ks, spot - IC_MULT * im, spot)
        else:
            if not deltas:
                return None
            calls = [(abs(d - DELTA), k) for (r, k), d in deltas.items() if r == "C" and k > spot]
            puts = [(abs(d + DELTA), -k) for (r, k), d in deltas.items() if r == "P" and k < spot]
            if not calls or not puts:
                return None
            kc, kp = min(calls)[1], -min(puts)[1]
        if not kc > kp:
            return None
        legs = [(-1, "C", kc), (-1, "P", kp), (1, "C", kc + IC_W), (1, "P", kp - IC_W)]
    elif name == "BWB":
        k = nearest(ks, spot - BWB_OFF * im, spot)
        legs = [(1, "P", k + BWB_UP), (-2, "P", k), (1, "P", k - BWB_DN)]
    else:
        raise ValueError(name)
    return legs if all(k in have for _, _, k in legs) else None


def _ncdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs_price(right, s, k, t, vol):
    if vol <= 0 or t <= 0:
        return intrinsic(right, k, s)
    d1 = (math.log(s / k) + 0.5 * vol * vol * t) / (vol * math.sqrt(t))
    d2 = d1 - vol * math.sqrt(t)
    c = s * _ncdf(d1) - k * _ncdf(d2)
    return c if right == "C" else c - s + k


def bs_delta(right, s, k, t, vol):
    d1 = (math.log(s / k) + 0.5 * vol * vol * t) / (vol * math.sqrt(t))
    return _ncdf(d1) if right == "C" else _ncdf(d1) - 1


def implied_vol(price, right, s, k, t):
    """Bisection on Black-Scholes (rate 0). None when the price is at or below intrinsic.
    Delta depends on vol x sqrt(t), which the price fixes, so the year-fraction convention
    does not move the delta."""
    if price <= intrinsic(right, k, s) + 1e-9:
        return None
    lo, hi = 1e-4, 20.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if bs_price(right, s, k, t, mid) > price:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


def trigger(cost_mid, credit_mid):
    """PS exit: 'TP' at 50% of the credit taken, 'SL' when the cost to close reaches 2x."""
    if cost_mid <= (1 - TARGET) * credit_mid:
        return "TP"
    if cost_mid >= STOP * credit_mid:
        return "SL"
    return None


def cell(xs):
    """xs: [(date, return_on_risk, dollar_pnl_per_share, risk_per_share)] in date order.
    t is clustered by ISO week; drawdown is on the cumulative 1-lot dollar P&L."""
    if len(xs) < 3:
        return {"n": len(xs)}
    vals = [v for _, v, _, _ in xs]
    n, m = len(vals), sum(vals) / len(vals)
    wk = {}
    for d, v, _, _ in xs:
        key = d.isocalendar()[:2]
        wk[key] = wk.get(key, 0.0) + (v - m)
    g = len(wk)
    se = math.sqrt(sum(u * u for u in wk.values()) * g / (g - 1)) / n if g > 1 else float("nan")
    eq = peak = dd = 0.0
    for _, _, p, _ in xs:
        eq += 100 * p
        peak = max(peak, eq)
        dd = max(dd, peak - eq)
    exc = [v for d, v, _, _ in xs if not (CRASH[0] <= d <= CRASH[1])]
    h1 = [v for d, v, _, _ in xs if d <= H1_END]
    h2 = [v for d, v, _, _ in xs if d > H1_END]

    def avg(a):
        return sum(a) / len(a) if a else float("nan")
    return {"n": n, "weeks": g, "mean": m, "med": statistics.median(vals), "t": m / se if se else float("nan"),
            "hit": sum(1 for v in vals if v > 0) / n, "exc": avg(exc), "h1": avg(h1), "h2": avg(h2),
            "dd": dd, "dd_risk": dd / (100 * statistics.median(r for _, _, _, r in xs)),
            "pnl": 100 * sum(p for _, _, p, _ in xs), "vals": vals}


def welch_t(a, b):
    if a.get("n", 0) < 3 or b.get("n", 0) < 3:
        return float("nan")
    se = math.sqrt(statistics.pvariance(a["vals"]) / a["n"] + statistics.pvariance(b["vals"]) / b["n"])
    return (a["mean"] - b["mean"]) / se if se else float("nan")


def fmt(c):
    if c.get("n", 0) < 3:
        return f"n={c.get('n', 0)}"
    return (f"n={c['n']}/{c['weeks']}w mean={c['mean']*100:+.1f}% med={c['med']*100:+.1f}% t_wk={c['t']:.2f} "
            f"hit={c['hit']*100:.0f}% h1={c['h1']*100:+.1f}% h2={c['h2']*100:+.1f}% exc={c['exc']*100:+.1f}% "
            f"pnl=${c['pnl']:.0f} maxDD=${c['dd']:.0f} ({c['dd_risk']:.1f}x risk)")


# ------------------------------------------------------------------ the algorithm
class OdteSpy(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2023, 1, 3)
        self.set_end_date(2025, 6, 30)
        self.set_cash(1_000_000)
        self.ev = {date(int(t[:4]), int(t[4:6]), int(t[6:8])): t[8:] for t in EVENTS.split(";")}
        self.spy = self.add_equity("SPY", Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
        try:
            self.vix = self.add_index("VIX", Resolution.MINUTE).symbol
        except Exception:
            self.vix = None
        self.subs, self.pos, self.rows, self.skips, self.spreads = {}, [], [], {}, {}
        self.hi = self.lo = None
        dr, t = self.date_rules.every_day(self.spy), self.time_rules
        for h, m in ENTRIES:
            self.schedule.on(dr, t.at(h - 1, 45), self.prep)  # quotes stream for 15 min before entry
            self.schedule.on(dr, t.at(h, m), lambda h=h, m=m: self.enter(100 * h + m))
        self.schedule.on(dr, t.at(*EXIT_HM), self.exit_all)
        self.schedule.on(dr, t.before_market_close(self.spy, 0), self.settle)

    def _skip(self, why):
        self.skips[why] = self.skips.get(why, 0) + 1

    def _q(self, r, k):
        s = self.subs.get((r, k))
        if s is None or not self.securities.contains_key(s):
            return None
        sec = self.securities[s]
        return sec.bid_price, sec.ask_price

    def prep(self):
        """Subscribe today's 0DTE strikes within spot +/- BAND that are not subscribed yet."""
        today, spot = self.time.date(), self.securities[self.spy].price
        if not spot:
            return
        for c in self.option_chain_provider.get_option_contract_list(self.spy, self.time):
            if c.id.date.date() != today or abs(c.id.strike_price - spot) > BAND:
                continue
            key = ("C" if c.id.option_right == OptionRight.CALL else "P", float(c.id.strike_price))
            if key not in self.subs:
                self.add_option_contract(c, Resolution.MINUTE)
                self.subs[key] = c

    def on_data(self, data):
        bar = data.bars[self.spy] if data.bars.contains_key(self.spy) else None
        if bar is not None and (self.time.hour, self.time.minute) > (9, 30):
            self.hi = bar.high if self.hi is None else max(self.hi, bar.high)
            self.lo = bar.low if self.lo is None else min(self.lo, bar.low)
        for p in self.pos:
            if p["ps"] is not None or self.time <= p["t_in"]:
                continue
            qs = {(r, k): self._q(r, k) for _, r, k in p["legs"]}
            # a far wing late in the day can show bid 0; the mark needs an ask on every leg
            if any(q is None or q[1] <= 0 for q in qs.values()):
                continue
            hit = trigger(mid_cost(p["legs"], qs), p["credit_mid"])
            if hit:
                p["ps"] = (hit, [close_cash(p["legs"], qs, f) - commission(p["legs"]) for f in FILLS])

    def enter(self, hm):
        today = self.time.date()
        close = self.securities[self.spy].exchange.hours.get_next_market_close(self.time, False)
        if close.date() != today or (close.hour, close.minute) != (16, 0):
            return self._skip(f"{hm}_early_close")  # half days: no 15:55 exit to measure
        spot = self.securities[self.spy].price
        ks = sorted({k for r, k in self.subs if r == "C"} & {k for r, k in self.subs if r == "P"})
        if not spot or not ks:
            return self._skip(f"{hm}_no_chain")
        k0 = nearest(ks, spot, spot)
        qc, qp = self._q("C", k0), self._q("P", k0)
        if not qc or not qp or min(qc + qp) <= 0:
            return self._skip(f"{hm}_atm_quote")
        im = (qc[0] + qc[1]) / 2 + (qp[0] + qp[1]) / 2
        rr = (self.hi - self.lo) / im if self.hi is not None and im > 0 else None
        vix = self.securities[self.vix].price if self.vix is not None else None
        sp = self.spreads.setdefault(hm, {"atm": [], "wing": []})
        sp["atm"].append(qc[1] - qc[0])
        w = self._q("C", k0 + IFLY_W)
        if w and w[1] > 0:
            sp["wing"].append(w[1] - w[0])
        mins = max((16 * 60 - (self.time.hour * 60 + self.time.minute)), 1)
        t_yr = mins / (252 * 390)
        deltas = {}
        for (r, k) in self.subs:
            if (r == "C" and k > spot) or (r == "P" and k < spot):
                q = self._q(r, k)
                if q and q[0] > 0 and q[1] > 0:
                    vol = implied_vol((q[0] + q[1]) / 2, r, spot, k, t_yr)
                    if vol:
                        deltas[(r, k)] = bs_delta(r, spot, k, t_yr, vol)
        label = self.ev.get(today, "none")
        for name in STRUCTS:
            legs = structure(name, ks, spot, im, deltas)
            if legs is None:
                self._skip(f"{name}_strike")
                continue
            qs = {(r, k): self._q(r, k) for _, r, k in legs}
            if any(q is None or q[0] <= 0 or q[1] <= 0 for q in qs.values()):
                self._skip(f"{name}_no_quote")
                continue
            if any(q[1] - q[0] > MAX_LEG_SPREAD for q in qs.values()):
                self._skip(f"{name}_wide")
                continue
            credit_mid = open_credit(legs, qs, 0.0)
            if credit_mid <= 0:
                self._skip(f"{name}_no_credit")
                continue
            credits = [open_credit(legs, qs, f) - commission(legs) for f in FILLS]
            self.pos.append({"d": today, "hm": hm, "name": name, "legs": legs, "label": label, "rr": rr,
                             "vix": vix, "im": im, "credit_mid": credit_mid, "credits": credits,
                             "risks": [max_risk(legs, c) for c in credits], "t_in": self.time, "ps": None})

    def exit_all(self):
        s1555 = self.securities[self.spy].price
        for p in self.pos:
            p["s1555"] = s1555
            qs = {(r, k): self._q(r, k) for _, r, k in p["legs"]}
            if any(q is None for q in qs.values()):
                self._skip("exit_missing_quote")
                p["T"] = None
                continue
            # a leg with no bid at 15:55 is worth ~0: selling it at 0 / buying at its ask is what trades
            qs = {key: (max(q[0], 0.0), max(q[1], q[0], 0.0)) for key, q in qs.items()}
            p["T"] = [close_cash(p["legs"], qs, f) - commission(p["legs"]) for f in FILLS]
            if p["ps"] is None:
                p["ps"] = ("T", p["T"])

    def settle(self):
        s = self.securities[self.spy].price
        for p in self.pos:
            if p.get("T") is None:
                continue
            p["s_close"] = s
            p["X"] = [sum(q * intrinsic(r, k, s) for q, r, k in p["legs"])] * len(FILLS)
            self.rows.append(p)
        self.pos = []
        for c in self.subs.values():
            try:
                self.remove_option_contract(c)
            except Exception:
                pass
        self.subs, self.hi, self.lo = {}, None, None

    # -------------------------------------------------------------- statistics
    def _xs(self, rows, exit_key, fi):
        out = []
        for p in rows:
            cash = p["T"] if exit_key == "T" else (p["ps"][1] if exit_key == "PS" else p["X"])
            pnl = p["credits"][fi] + cash[fi]
            out.append((p["d"], pnl / p["risks"][fi], pnl, p["risks"][fi]))
        return out

    def on_end_of_algorithm(self):
        rows = sorted(self.rows, key=lambda p: (p["d"], p["hm"]))
        pre = [p for p in rows if PRE[0] <= p["d"] <= PRE[1]]
        disc = [p for p in rows if DISC[0] <= p["d"] <= DISC[1]]
        lines = []
        for win, rs in (("DISC", disc), ("PRE2023", pre)):
            base = [p for p in rs if p["label"] == "none"]
            for name in STRUCTS:
                for h, m in ENTRIES:
                    hm = 100 * h + m
                    sel = [p for p in base if p["name"] == name and p["hm"] == hm]
                    for ex in ("T", "PS"):
                        fis = range(len(FILLS)) if win == "DISC" else (BAR_FILL,)
                        for fi in fis:
                            c = cell(self._xs(sel, ex, fi))
                            tag = "PRIMARY" if (name, hm, ex) == PRIMARY else "secondary"
                            lines.append(f"CELL,{win},{name},{hm},{ex},f={FILLS[fi]:.2f},{tag},{fmt(c)}")
                            if win == "DISC" and (name, hm, ex) == PRIMARY:
                                self.set_runtime_statistic(f"PRIMARY.f{FILLS[fi]:.2f}", fmt(c)[:199])
            # flagged event days and the expiry sensitivity, primary structure only
            sel = [p for p in rs if p["label"] != "none" and p["name"] == "IFLY" and p["hm"] == 1400]
            lines.append(f"CELL,{win},IFLY,1400,T,f=0.10,EVENT_DAYS,{fmt(cell(self._xs(sel, 'T', BAR_FILL)))}")
            sel = [p for p in base if p["name"] == "IFLY" and p["hm"] == 1400]
            lines.append(f"CELL,{win},IFLY,1400,EXPIRY,f=0.10,sensitivity,{fmt(cell(self._xs(sel, 'X', BAR_FILL)))}")
        # conditioning: thresholds = 2023 medians per entry time, applied to discovery
        for h, m in ENTRIES:
            hm = 100 * h + m
            p23 = [p for p in pre if p["label"] == "none" and p["name"] == "IFLY" and p["hm"] == hm]
            dsel = [p for p in disc if p["label"] == "none" and p["name"] == "IFLY" and p["hm"] == hm]
            uncond = cell(self._xs(dsel, "T", BAR_FILL))
            for var in ("rr", "vix"):
                v23 = [p[var] for p in p23 if p[var] is not None]
                if len(v23) < 20:
                    lines.append(f"COND,{hm},{var},threshold=none (2023 n={len(v23)})")
                    continue
                thr = statistics.median(v23)
                for side, f in (("low", lambda x: x <= thr), ("high", lambda x: x > thr)):
                    sub = [p for p in dsel if p[var] is not None and f(p[var])]
                    c = cell(self._xs(sub, "T", BAR_FILL))
                    lines.append(f"COND,{hm},{var},{side},thr={thr:.3f},f=0.10,{fmt(c)} t_vs_uncond={welch_t(c, uncond):.2f}")
        for hm, sp in sorted(self.spreads.items()):
            for leg, v in sp.items():
                if v:
                    lines.append(f"SPREAD,{hm},{leg},median=${statistics.median(v):.3f},p90=${sorted(v)[int(0.9*(len(v)-1))]:.3f},n={len(v)}")
        lines.append("SKIPS," + ",".join(f"{k}={v}" for k, v in sorted(self.skips.items())))
        for ln in lines:  # cells first: if QC truncates the log, the trade rows go, not the cells
            self.log(ln)
        self.set_runtime_statistic("rows", str(len(rows)))
        self.set_runtime_statistic("cell_lines", str(len(lines)))

        def g(x):
            return "" if x is None else f"{x:.2f}"
        for p in rows:  # per-trade rows: credits / closing cash per share at f = 0, 0.10, 0.25
            if (p["name"], p["hm"]) != ROW_FILTER[:2] or p["d"] < ROW_FILTER[2]:
                continue
            self.log("ROW," + ",".join([p["d"].strftime("%y%m%d"), str(p["hm"]), p["name"], p["label"],
                                        g(p.get("s1555")), g(p.get("s_close")),
                                        g(p["rr"]), g(p["vix"]), g(p["im"]), g(p["credit_mid"])]
                                       + [g(x) for x in p["credits"]] + [g(x) for x in p["risks"]]
                                       + [g(x) for x in p["T"]] + [p["ps"][0]] + [g(x) for x in p["ps"][1]]
                                       + [g(p["X"][0])]))
