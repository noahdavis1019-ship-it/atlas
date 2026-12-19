# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: SPX 0DTE settle test, VALIDATION ONLY.
# Pre-registration: reports/strategy_drafts/0DTE-preregistration.md v2.1 (H1, H2). ONE pass,
# dispatched by the head of desk through the qc_backtest workflow (CI), final, no reruns except for
# infrastructure failure. This lane never dispatches it (research_desk/LOOP.md: validation is CI's).
#
# Window: 2025-07-01..2025-12-31, hard-coded. There is no discovery code path.
# Trade: SPXW expiring the same day, entered at 14:00 ET, held to the PM cash settlement.
#   IFLY: short call + put at the strike nearest spot; long wings at the strikes nearest
#   spot +/- 1% (as SPY IFLY in v2).
#   Settlement: payoff at the SPX index price at 16:00. No exit trade, no exit commission.
#   Return = P&L / max risk (1-lot, from the expiry payoff).
# H1: every non-event day. H2: days with range ratio <= 2.983, where
#   range ratio = (SPX high - low, 09:30 -> 14:00) / IM, and IM = ATM straddle mid at 14:00.
#   2.983 = the 2023 SPY median at 14:00, fixed in v1 (odte_spy COND line), not refit.
# Fills f in (0, 0.10, 0.25): buy mid + f x spread, sell mid - f x spread; $0.65/contract at entry
#   (as registered; real SPX index-option fees are higher and are not modelled).
# BAR (f = 0.10, non-event days):
#   H1: t_wk >= 2, mean > 0.
#   H2: t_wk >= 2, mean > 0, and mean(H2) > mean(H1) on the same days (Welch t reported).
#   Reported: n, both halves (2025-07..09 / 2025-10..12), worst week, max drawdown per 1-lot, and
#   the 14:00 quoted spread per leg type. Event days (CPI/NFP/PCE/FOMC, catalysts/macro_calendar.csv)
#   are left out of H1/H2, as in the v1 cell this test came from, and reported as their own line.
# Tradeability (SPX-specific, fixed before the pass; SPY's $0.05 cap would refuse every SPX leg):
#   every leg has bid > 0 and ask > 0, and spread <= max($0.50, 10% of its mid). Skips are counted.
# Research only: runs on QuantConnect, never on the Atlas account.
try:
    from AlgorithmImports import *
except ImportError:  # local tests import the pure functions below
    QCAlgorithm = object
    from datetime import date, datetime, timedelta
import math
import statistics

START, END = date(2025, 7, 1), date(2025, 12, 31)
H1_END = date(2025, 9, 30)
RANGE_CUT = 2.983
FILLS = (0.0, 0.10, 0.25)
BAR_FILL = 1
COMM = 0.65 / 100
WING_PCT = 0.01
WING_TOL = 0.0025          # 0.25% of spot (~15 SPX points, three $5 strikes)
SPREAD_ABS, SPREAD_REL = 0.50, 0.10
EVENTS = "20250703nfp;20250715cpi;20250730fomc;20250731pce;20250801nfp;20250812cpi;20250829pce;20250905nfp;20250911cpi;20250917fomc;20250926pce;20251024cpi;20251029fomc;20251120nfp;20251205pce;20251210fomc;20251216nfp;20251218cpi"


def px(bid, ask, side, f):
    return (bid + ask) / 2 + side * f * (ask - bid)


def nearest(ks, target, spot):
    """Strike nearest target; a tie goes to the strike farther from spot."""
    return min(ks, key=lambda k: (abs(k - target), -abs(k - spot)))


def ifly(ks, spot):
    """[(qty, right, strike)] or None when the wings collapse onto the body."""
    ks = sorted(ks)
    k0 = nearest(ks, spot, spot)
    tc, tp = spot * (1 + WING_PCT), spot * (1 - WING_PCT)
    kc, kp = nearest(ks, tc, spot), nearest(ks, tp, spot)
    # a truncated chain must not shrink the wings silently: each wing within WING_TOL x spot of target
    if not kc > k0 > kp or abs(kc - tc) > WING_TOL * spot or abs(kp - tp) > WING_TOL * spot:
        return None
    return [(-1, "C", k0), (-1, "P", k0), (1, "C", kc), (1, "P", kp)]


def leg_ok(bid, ask):
    mid = (bid + ask) / 2
    return bid > 0 and ask > 0 and (ask - bid) <= max(SPREAD_ABS, SPREAD_REL * mid)


# NYSE 13:00 early closes: no 16:00 settle to measure. Listed because QC's exchange-hours lookup
# for the SPX index refused every January 2024 day in two dry runs (50533930664, 50534196553).
HALF_DAYS = {date(2024, 7, 3), date(2024, 11, 29), date(2024, 12, 24),
             date(2025, 7, 3), date(2025, 11, 28), date(2025, 12, 24)}


def full_session(today):
    return today not in HALF_DAYS


def intrinsic(right, k, s):
    return max(s - k, 0.0) if right == "C" else max(k - s, 0.0)


def credit(legs, quotes, f):
    """Cash received to open, per index point, after entry commission."""
    return sum(-q * px(*quotes[(r, k)], 1 if q > 0 else -1, f) for q, r, k in legs) - \
        sum(abs(q) for q, _, _ in legs) * COMM


def payoff(legs, s):
    return sum(q * intrinsic(r, k, s) for q, r, k in legs)


def max_risk(legs, cr):
    ks = sorted({k for _, _, k in legs})
    return -min(cr + payoff(legs, s) for s in [0.0] + ks + [ks[-1] * 10])


def stats(xs):
    """xs: [(date, return_on_risk, pnl_points, risk_points)] in date order."""
    if len(xs) < 3:
        return {"n": len(xs)}
    vals = [v for _, v, _, _ in xs]
    n, m = len(vals), sum(vals) / len(vals)
    wk, wk_pnl = {}, {}
    for d, v, p, _ in xs:
        key = d.isocalendar()[:2]
        wk[key] = wk.get(key, 0.0) + (v - m)
        wk_pnl[key] = wk_pnl.get(key, 0.0) + 100 * p
    g = len(wk)
    se = math.sqrt(sum(u * u for u in wk.values()) * g / (g - 1)) / n if g > 1 else float("nan")
    eq = peak = dd = 0.0
    for _, _, p, _ in xs:
        eq += 100 * p
        peak = max(peak, eq)
        dd = max(dd, peak - eq)
    h1 = [v for d, v, _, _ in xs if d <= H1_END]
    h2 = [v for d, v, _, _ in xs if d > H1_END]
    avg = lambda a: sum(a) / len(a) if a else float("nan")  # noqa: E731
    return {"n": n, "weeks": g, "mean": m, "med": statistics.median(vals), "t": m / se if se else float("nan"),
            "h1": avg(h1), "h2": avg(h2), "worst_week": min(wk_pnl.values()), "dd": dd,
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
            f"h1={c['h1']*100:+.1f}% h2={c['h2']*100:+.1f}% worst_week=${c['worst_week']:.0f} "
            f"maxDD=${c['dd']:.0f} pnl=${c['pnl']:.0f}")


class EvSpxSettleVal(QCAlgorithm):
    def initialize(self):
        self.set_start_date(START.year, START.month, START.day)
        self.set_end_date(END.year, END.month, END.day)
        self.set_cash(1_000_000)
        self.ev = {date(int(t[:4]), int(t[4:6]), int(t[6:8])): t[8:] for t in EVENTS.split(";")}
        self.spx = self.add_index("SPX", Resolution.MINUTE).symbol
        opt = self.add_index_option(self.spx, "SPXW", Resolution.MINUTE)
        opt.set_filter(lambda u: u.include_weeklys().expiration(0, 0).strikes(-25, 25))
        self.canon = opt.symbol
        self.chain, self.hi, self.lo, self.pos, self.rows, self.skips = None, None, None, None, [], {}
        self.spreads = {"atm": [], "wing": []}
        dr, t = self.date_rules.every_day(self.spx), self.time_rules
        self.schedule.on(dr, t.at(14, 0), self.enter)
        self.schedule.on(dr, t.at(16, 0), self.settle)

    def _skip(self, why):
        self.skips[why] = self.skips.get(why, 0) + 1

    def on_data(self, data):
        ch = data.option_chains.get(self.canon)
        if ch is not None:
            self.chain = ch
        if data.bars.contains_key(self.spx) and (self.time.hour, self.time.minute) > (9, 30):
            b = data.bars[self.spx]
            self.hi = b.high if self.hi is None else max(self.hi, b.high)
            self.lo = b.low if self.lo is None else min(self.lo, b.low)

    def enter(self):
        today = self.time.date()
        if not full_session(today):
            return self._skip("early_close")
        spot = self.securities[self.spx].price
        cs = [c for c in self.chain if c.expiry.date() == today] if self.chain is not None else []
        if not spot or not cs:
            return self._skip("no_0dte_chain")
        q = {("C" if c.right == OptionRight.CALL else "P", float(c.strike)): (c.bid_price, c.ask_price) for c in cs}
        ks = sorted({k for r, k in q if r == "C"} & {k for r, k in q if r == "P"})
        legs = ifly(ks, spot) if ks else None
        if legs is None:
            return self._skip("strikes")
        k0 = legs[0][2]
        atm_c, atm_p = q[("C", k0)], q[("P", k0)]
        self.spreads["atm"] += [atm_c[1] - atm_c[0], atm_p[1] - atm_p[0]]
        self.spreads["wing"] += [q[(r, k)][1] - q[(r, k)][0] for qq, r, k in legs if qq > 0]
        if not all(leg_ok(*q[(r, k)]) for _, r, k in legs):
            return self._skip("quote")
        im = sum((b + a) / 2 for b, a in (atm_c, atm_p))
        rr = (self.hi - self.lo) / im if self.hi is not None and im > 0 else None
        quotes = {(r, k): q[(r, k)] for _, r, k in legs}
        crs = [credit(legs, quotes, f) for f in FILLS]
        if crs[0] <= 0:
            return self._skip("no_credit")
        self.pos = {"d": today, "legs": legs, "crs": crs, "risks": [max_risk(legs, c) for c in crs],
                    "rr": rr, "label": self.ev.get(today, "none")}

    def settle(self):
        p, self.pos = self.pos, None
        self.hi = self.lo = None
        if p is None:
            return
        s = self.securities[self.spx].price
        p["pay"] = payoff(p["legs"], s)
        self.rows.append(p)

    def _xs(self, rows, fi):
        return [(p["d"], (p["crs"][fi] + p["pay"]) / p["risks"][fi], p["crs"][fi] + p["pay"], p["risks"][fi])
                for p in rows]

    def on_end_of_algorithm(self):
        rows = sorted(self.rows, key=lambda p: p["d"])
        base = [p for p in rows if p["label"] == "none"]
        h2 = [p for p in base if p["rr"] is not None and p["rr"] <= RANGE_CUT]
        # Every verdict number goes to runtime statistics (kept in the backtest JSON). QC caps logs
        # at 100 KB per backtest and per day across the account, so the log is a best-effort copy.
        stat = {}
        for fi, f in enumerate(FILLS):
            a, b = stats(self._xs(base, fi)), stats(self._xs(h2, fi))
            stat[f"H1.f{f:.2f}"] = fmt(a)
            stat[f"H2.f{f:.2f}"] = fmt(b)
            stat[f"H2_vs_H1.f{f:.2f}"] = (f"mean_diff={(b.get('mean', float('nan')) - a.get('mean', float('nan')))*100:+.1f}% "
                                         f"welch_t={welch_t(b, a):.2f}")
        ev = [p for p in rows if p["label"] != "none"]
        stat["EVENT_DAYS.f0.10"] = fmt(stats(self._xs(ev, BAR_FILL)))
        for leg, v in self.spreads.items():
            stat[f"SPREAD.1400.{leg}"] = (f"median=${statistics.median(v):.2f} p90=${sorted(v)[int(0.9*(len(v)-1))]:.2f} n={len(v)}"
                                          if v else "n=0")
        stat["skips"] = ",".join(f"{k}={v}" for k, v in sorted(self.skips.items())) or "none"
        for k, val in stat.items():
            self.set_runtime_statistic(k, val[:199])
            self.log(f"{k},{val}")
        for p in rows:  # about 125 days: the whole record fits in the log
            self.log("ROW," + ",".join([p["d"].strftime("%y%m%d"), p["label"], "" if p["rr"] is None else f"{p['rr']:.3f}"]
                                       + [f"{x:.2f}" for x in p["crs"]] + [f"{x:.2f}" for x in p["risks"]]
                                       + [f"{p['pay']:.2f}"] + [f"{q}{r}{k:g}" for q, r, k in p["legs"]]))
        self.set_runtime_statistic("rows", str(len(rows)))
