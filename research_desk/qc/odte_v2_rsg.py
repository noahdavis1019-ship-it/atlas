# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: 0DTE v2, cell RS-G on SPY at 14:00 (the
# PRIMARY v2 cell). Pre-registration: reports/strategy_drafts/0DTE-preregistration.md v2, v2.1, item 6.
# Reason the range should hold: dealers long gamma (net GEX > 0 at the prior close) hedge against moves.
# Trade: SPY IFLY expiring the same day, entered 14:00 ET, closed 15:55. Short call + put at the
#   strike nearest spot, long wings at the strikes nearest spot +/- 1% (each within 0.25% of spot of
#   its target, else skipped). Fills f = 0 / 0.10 / 0.25 of the spread against us on every leg,
#   $0.65/contract/side (odte_core = v1's arithmetic, verbatim). Return = P&L / max risk.
#   Tradeability as v1: a bid and an ask on every leg, spread <= $0.05.
# Cells (non-event, non-flagged sessions):
#   RSG.pos  IFLY on GEX > 0 sessions       <- the test: t_wk >= 2 at f = 0.10 (PRIMARY)
#   CTRL     IFLY on every session (the control); RSG.pos must beat it, Welch t >= 2
#   RSG.neg  IFLY on GEX < 0 sessions (the contrast)
#   Event days (macro calendar) and GEX-flagged sessions are reported apart.
# GEX at 09:35 from QC's daily option universe (option_chain): open interest + implied_volatility
#   as of the prior close, spot = underlying_last_price, t = (expiry - prior trading day) / 365,
#   gex_universe (<= 7 days, +/- 5%), market_levels.net_gex. Flag (item 6): gamma_quality > 2%.
# Windows: 2023 pre-check (reported, not in the bar); discovery 2024-01-02..2025-06-30; ENDS 2025-06-30.
# Every verdict number goes to runtime statistics (QC's log cap is 100 KB per day).
# Research only: runs on QuantConnect, never on the Atlas account.
try:
    from AlgorithmImports import *
except ImportError:  # local tests import the pure functions below
    QCAlgorithm = object
    from datetime import date, datetime, timedelta
import statistics

try:  # on QC run_qc uploads both files beside main.py; locally they live in research_desk/
    from market_levels import GAMMA_FLAG, gamma_quality, gex_universe, net_gex
    from odte_core import cell, close_cash, commission, fmt, max_risk, nearest, open_credit, welch_t
except ImportError:
    from research_desk.market_levels import GAMMA_FLAG, gamma_quality, gex_universe, net_gex
    from research_desk.odte_core import cell, close_cash, commission, fmt, max_risk, nearest, open_credit, welch_t

EVENTS = "20230106nfp;20230112cpi;20230127pce;20230201fomc;20230203nfp;20230214cpi;20230224pce;20230310nfp;20230314cpi;20230322fomc;20230331pce;20230407nfp;20230412cpi;20230428pce;20230503fomc;20230505nfp;20230510cpi;20230526pce;20230602nfp;20230613cpi;20230614fomc;20230630pce;20230707nfp;20230712cpi;20230726fomc;20230728pce;20230804nfp;20230810cpi;20230831pce;20230901nfp;20230913cpi;20230920fomc;20230929pce;20231006nfp;20231012cpi;20231027pce;20231101fomc;20231103nfp;20231114cpi;20231130pce;20231208nfp;20231212cpi;20231213fomc;20231222pce;20240105nfp;20240111cpi;20240126pce;20240131fomc;20240202nfp;20240213cpi;20240229pce;20240308nfp;20240312cpi;20240320fomc;20240329pce;20240405nfp;20240410cpi;20240426pce;20240501fomc;20240503nfp;20240515cpi;20240531pce;20240607nfp;20240612cpi;20240612fomc;20240628pce;20240705nfp;20240711cpi;20240726pce;20240731fomc;20240802nfp;20240814cpi;20240830pce;20240906nfp;20240911cpi;20240918fomc;20240927pce;20241004nfp;20241010cpi;20241031pce;20241101nfp;20241107fomc;20241113cpi;20241127pce;20241206nfp;20241211cpi;20241218fomc;20241220pce;20250110nfp;20250115cpi;20250129fomc;20250131pce;20250207nfp;20250212cpi;20250228pce;20250307nfp;20250312cpi;20250319fomc;20250328pce;20250404nfp;20250410cpi;20250430pce;20250502nfp;20250507fomc;20250513cpi;20250530pce;20250606nfp;20250611cpi;20250618fomc;20250627pce"
ENTRY, EXIT_HM = (14, 0), (15, 55)
FILLS = (0.0, 0.10, 0.25)
BAR_FILL = 1
WING_PCT, WING_TOL = 0.01, 0.0025
MAX_LEG_SPREAD = 0.05
BAND = 15                       # subscribe strikes within spot +/- $15 at 13:45 (wings sit ~$5 out)
PRE = (date(2023, 1, 1), date(2023, 12, 31))
DISC = (date(2024, 1, 2), date(2025, 6, 30))


def ifly_pct(ks, spot):
    """IFLY legs with wings at the strikes nearest spot +/- WING_PCT, or None when a wing lands
    more than WING_TOL x spot from its target (a thin chain must not shrink the wings)."""
    k0 = nearest(ks, spot, spot)
    tc, tp = spot * (1 + WING_PCT), spot * (1 - WING_PCT)
    kc, kp = nearest(ks, tc, spot), nearest(ks, tp, spot)
    if not kc > k0 > kp or abs(kc - tc) > WING_TOL * spot or abs(kp - tp) > WING_TOL * spot:
        return None
    return [(-1, "C", k0), (-1, "P", k0), (1, "C", kc), (1, "P", kp)]


def snapshot_gex(rows, today, prev_day):
    """rows: dicts right, strike, expiry (date), iv, oi, qc_gamma, und. Returns
    (net GEX, gamma_quality, n in universe) using the item-6 convention."""
    und = next((r["und"] for r in rows if r.get("und")), None)
    if not und:
        return None, None, 0
    snap = [{"right": r["right"], "strike": r["strike"], "t": (r["expiry"] - prev_day).days / 365.0,
             "iv": r["iv"], "oi": r["oi"], "days": (r["expiry"] - today).days, "qc_gamma": r["qc_gamma"]}
            for r in rows if r["expiry"] >= today]
    uni = gex_universe(snap, und)
    q = gamma_quality([s for s in uni], und)
    return net_gex(uni, und), q, len(uni)


class OdteV2Rsg(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2023, 1, 3)
        self.set_end_date(2025, 6, 30)
        self.set_cash(1_000_000)
        self.ev = {date(int(t[:4]), int(t[4:6]), int(t[6:8])): t[8:] for t in EVENTS.split(";")}
        self.spy = self.add_equity("SPY", Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
        self.subs, self.pos, self.rows, self.skips = {}, None, [], {}
        self.prev_session, self.day = None, {}
        dr, t = self.date_rules.every_day(self.spy), self.time_rules
        self.schedule.on(dr, t.at(9, 35), self.gex)
        self.schedule.on(dr, t.at(13, 45), self.prep)
        self.schedule.on(dr, t.at(*ENTRY), self.enter)
        self.schedule.on(dr, t.at(*EXIT_HM), self.exit)

    def _skip(self, why):
        self.skips[why] = self.skips.get(why, 0) + 1

    def gex(self):
        today = self.time.date()
        prev = self.prev_session
        if prev is None:  # first session: previous weekday (a holiday here gets flagged, not trusted)
            prev = today - timedelta(days=1)
            while prev.weekday() >= 5:
                prev -= timedelta(days=1)
        self.prev_session = today
        self.day = {"d": today, "gex": None, "q": None}
        try:
            chain = list(self.option_chain(self.spy))
        except Exception:
            return self._skip("gex_no_snapshot")
        rows = []
        for c in chain:
            g = c.greeks.gamma if getattr(c, "greeks", None) is not None else None
            rows.append({"right": "C" if c.right == OptionRight.CALL else "P", "strike": float(c.strike),
                         "expiry": c.expiry.date(), "iv": float(getattr(c, "implied_volatility", 0) or 0),
                         "oi": float(getattr(c, "open_interest", 0) or 0), "qc_gamma": float(g or 0),
                         "und": float(getattr(c, "underlying_last_price", 0) or 0)})
        g, q, n = snapshot_gex(rows, today, prev)
        self.day.update({"gex": g, "q": q, "n_uni": n})

    def prep(self):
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

    def _q(self, r, k):
        s = self.subs.get((r, k))
        if s is None or not self.securities.contains_key(s):
            return None
        sec = self.securities[s]
        return sec.bid_price, sec.ask_price

    def enter(self):
        today = self.time.date()
        close = self.securities[self.spy].exchange.hours.get_next_market_close(self.time, False)
        if close.date() != today or (close.hour, close.minute) != (16, 0):
            return self._skip("early_close")  # SPY equity hours: this check worked in v1 (5 per entry time)
        spot = self.securities[self.spy].price
        ks = sorted({k for r, k in self.subs if r == "C"} & {k for r, k in self.subs if r == "P"})
        legs = ifly_pct(ks, spot) if spot and ks else None
        if legs is None:
            return self._skip("strikes")
        qs = {(r, k): self._q(r, k) for _, r, k in legs}
        if any(q is None or q[0] <= 0 or q[1] <= 0 for q in qs.values()):
            return self._skip("no_quote")
        if any(q[1] - q[0] > MAX_LEG_SPREAD for q in qs.values()):
            return self._skip("wide")
        if open_credit(legs, qs, 0.0) <= 0:
            return self._skip("no_credit")
        credits = [open_credit(legs, qs, f) - commission(legs) for f in FILLS]
        g, q = (self.day.get("gex"), self.day.get("q")) if self.day.get("d") == today else (None, None)
        flagged = q is None or not (q <= GAMMA_FLAG) or g is None
        self.pos = {"d": today, "legs": legs, "credits": credits, "risks": [max_risk(legs, c) for c in credits],
                    "label": self.ev.get(today, "none"), "gex": g, "q": q, "flag": flagged}

    def exit(self):
        p, self.pos = self.pos, None
        if p is not None:
            qs = {(r, k): self._q(r, k) for _, r, k in p["legs"]}
            if any(q is None for q in qs.values()):
                self._skip("exit_missing_quote")
            else:
                qs = {key: (max(q[0], 0.0), max(q[1], q[0], 0.0)) for key, q in qs.items()}
                p["T"] = [close_cash(p["legs"], qs, f) - commission(p["legs"]) for f in FILLS]
                self.rows.append(p)
        for c in self.subs.values():
            try:
                self.remove_option_contract(c)
            except Exception:
                pass
        self.subs = {}

    def _xs(self, rows, fi):
        return [(p["d"], (p["credits"][fi] + p["T"][fi]) / p["risks"][fi], p["credits"][fi] + p["T"][fi],
                 p["risks"][fi]) for p in rows]

    def on_end_of_algorithm(self):
        rows = sorted(self.rows, key=lambda p: p["d"])
        stat = {}
        for win, (lo, hi) in (("DISC", DISC), ("PRE2023", PRE)):
            rs = [p for p in rows if lo <= p["d"] <= hi]
            ok = [p for p in rs if p["label"] == "none" and not p["flag"]]
            pos = [p for p in ok if p["gex"] > 0]
            neg = [p for p in ok if p["gex"] < 0]
            fis = range(len(FILLS)) if win == "DISC" else (BAR_FILL,)
            for fi in fis:
                f = FILLS[fi]
                a, c = cell(self._xs(pos, fi)), cell(self._xs(ok, fi))
                stat[f"{win}.RSG.pos.f{f:.2f}"] = fmt(a)
                stat[f"{win}.CTRL.f{f:.2f}"] = fmt(c)
                stat[f"{win}.RSG_vs_CTRL.f{f:.2f}"] = (f"mean_diff={(a.get('mean', float('nan')) - c.get('mean', float('nan')))*100:+.1f}% "
                                                       f"welch_t={welch_t(a, c):.2f}")
            stat[f"{win}.RSG.neg.f0.10"] = fmt(cell(self._xs(neg, BAR_FILL)))
            stat[f"{win}.FLAGGED.f0.10"] = fmt(cell(self._xs([p for p in rs if p["label"] == "none" and p["flag"]], BAR_FILL)))
            stat[f"{win}.EVENT_DAYS.f0.10"] = fmt(cell(self._xs([p for p in rs if p["label"] != "none"], BAR_FILL)))
            stat[f"{win}.days"] = f"traded={len(rs)} ok={len(ok)} gex_pos={len(pos)} gex_neg={len(neg)} flagged={sum(p['flag'] for p in rs)}"
        stat["skips"] = ",".join(f"{k}={v}" for k, v in sorted(self.skips.items())) or "none"
        for k, v in stat.items():
            self.set_runtime_statistic(k, v[:199])
