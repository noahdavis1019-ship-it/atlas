# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: 0DTE v2, the remaining SPY cells.
# Pre-registration: reports/strategy_drafts/0DTE-preregistration.md v2 / v2.1 / items 6-7.
# Range-sellers, entered 12:00 and 14:00, closed 15:55, each against a control on the same days:
#   RS-P  IFLY centred on the max-OI strike expiring today, when it is within 0.5 x IM of spot
#         (pinning).                                   Control: ATM IFLY on the same days.
#   RS-W  IC with shorts at the call wall / put wall, both 0.5-2.0 x IM from spot (dealers defend
#         heavy OI).                                    Control: IC1 (+/- 1 x IM) on the same days.
#   RS-V  IC with shorts at the first strikes outside the prior session's VAH / VAL, spot inside
#         value, both edges 0.5-2.0 x IM away (accepted value rotates). Control: IC1, same days.
#   RS-I  ATM IFLY when IM / RV20 >= the 2023 p67 at that entry time (rich implied).
#                                                       Control: ATM IFLY on every day.
# Breakouts, entered 10:00, closed 15:55:
#   BO-G  long ATM straddle on GEX < 0 days (dealers short gamma), unflagged days only.
#                                                       Control: the straddle on every unflagged day.
#   BO-V  debit spread away from value (long ATM, short at 1 x IM) when spot is outside the prior
#         value area at 10:00.   Control: the same spread, pointed by the 09:30-10:00 move, every day.
# IFLY wings: strikes nearest (centre +/- 1% of spot); IC wings 0.6% of spot beyond each short;
#   a wing more than 0.25% of spot from its target is refused. Tradeability as v1: bid and ask on
#   every leg, spread <= $0.05. Fills f = 0 / 0.10 / 0.25, $0.65/contract/side (odte_core = v1).
# BAR (f = 0.10, non-event discovery days): n >= 80, mean > 0, t_wk >= 3 (every cell here is
#   secondary), both halves > 0, ex-crash > 0, beats its control by Welch t >= 2. Item 7: QQQ/IWM
#   only for a mechanism whose SPY cell has t >= 2 and Welch t >= 1.5.
# Windows: 2023 pre-check (also sets RS-I's p67); discovery 2024-01-02..2025-06-30; ENDS 2025-06-30.
# All verdict numbers go to runtime statistics (QC's log cap is 100 KB per day).
# Research only: runs on QuantConnect, never on the Atlas account.
try:
    from AlgorithmImports import *
except ImportError:  # local tests import the pure functions below
    QCAlgorithm = object
    from datetime import date, datetime, timedelta
import statistics

try:  # on QC run_qc uploads both files beside main.py; locally they live in research_desk/
    from market_levels import GAMMA_FLAG, gamma_quality, gex_universe, max_oi_strike, net_gex, value_area, walls
    from odte_core import cell, close_cash, commission, fmt, max_risk, nearest, open_credit, welch_t
except ImportError:
    from research_desk.market_levels import (GAMMA_FLAG, gamma_quality, gex_universe, max_oi_strike, net_gex,
                                             value_area, walls)
    from research_desk.odte_core import cell, close_cash, commission, fmt, max_risk, nearest, open_credit, welch_t

EVENTS = "20230106nfp;20230112cpi;20230127pce;20230201fomc;20230203nfp;20230214cpi;20230224pce;20230310nfp;20230314cpi;20230322fomc;20230331pce;20230407nfp;20230412cpi;20230428pce;20230503fomc;20230505nfp;20230510cpi;20230526pce;20230602nfp;20230613cpi;20230614fomc;20230630pce;20230707nfp;20230712cpi;20230726fomc;20230728pce;20230804nfp;20230810cpi;20230831pce;20230901nfp;20230913cpi;20230920fomc;20230929pce;20231006nfp;20231012cpi;20231027pce;20231101fomc;20231103nfp;20231114cpi;20231130pce;20231208nfp;20231212cpi;20231213fomc;20231222pce;20240105nfp;20240111cpi;20240126pce;20240131fomc;20240202nfp;20240213cpi;20240229pce;20240308nfp;20240312cpi;20240320fomc;20240329pce;20240405nfp;20240410cpi;20240426pce;20240501fomc;20240503nfp;20240515cpi;20240531pce;20240607nfp;20240612cpi;20240612fomc;20240628pce;20240705nfp;20240711cpi;20240726pce;20240731fomc;20240802nfp;20240814cpi;20240830pce;20240906nfp;20240911cpi;20240918fomc;20240927pce;20241004nfp;20241010cpi;20241031pce;20241101nfp;20241107fomc;20241113cpi;20241127pce;20241206nfp;20241211cpi;20241218fomc;20241220pce;20250110nfp;20250115cpi;20250129fomc;20250131pce;20250207nfp;20250212cpi;20250228pce;20250307nfp;20250312cpi;20250319fomc;20250328pce;20250404nfp;20250410cpi;20250430pce;20250502nfp;20250507fomc;20250513cpi;20250530pce;20250606nfp;20250611cpi;20250618fomc;20250627pce"
ENTRIES = ((10, 0), (12, 0), (14, 0))
EXIT_HM = (15, 55)
FILLS = (0.0, 0.10, 0.25)
BAR_FILL = 1
WING_PCT, IC_WING_PCT, WING_TOL = 0.01, 0.006, 0.0025
PIN_MAX_IM = 0.5
BAND_LO, BAND_HI = 0.5, 2.0
RICH_Q = 0.67
MAX_LEG_SPREAD = 0.05
SUB_BAND = 15
PRE = (date(2023, 1, 1), date(2023, 12, 31))
DISC = (date(2024, 1, 2), date(2025, 6, 30))


# ------------------------------------------------------------------ pure helpers (tested locally)
def in_band(dist, im):
    return BAND_LO * im <= dist <= BAND_HI * im


def _wing(ks, target, spot):
    k = nearest(ks, target, spot)
    return k if abs(k - target) <= WING_TOL * spot else None


def fly_at(ks, spot, k0):
    if k0 not in ks:
        return None
    kc, kp = _wing(ks, k0 + WING_PCT * spot, spot), _wing(ks, k0 - WING_PCT * spot, spot)
    if kc is None or kp is None or not kc > k0 > kp:
        return None
    return [(-1, "C", k0), (-1, "P", k0), (1, "C", kc), (1, "P", kp)]


def atm_fly(ks, spot):
    return fly_at(ks, spot, nearest(ks, spot, spot))


def pin_fly(ks, spot, k_pin, im):
    if k_pin is None or abs(k_pin - spot) > PIN_MAX_IM * im:
        return None
    return fly_at(ks, spot, k_pin)


def condor(ks, spot, kc, kp):
    if kc is None or kp is None or not kc > spot > kp or kc not in ks or kp not in ks:
        return None
    wc, wp = _wing(ks, kc + IC_WING_PCT * spot, spot), _wing(ks, kp - IC_WING_PCT * spot, spot)
    if wc is None or wp is None or not wc > kc or not wp < kp:
        return None
    return [(-1, "C", kc), (-1, "P", kp), (1, "C", wc), (1, "P", wp)]


def ic1(ks, spot, im):
    return condor(ks, spot, nearest(ks, spot + im, spot), nearest(ks, spot - im, spot))


def wall_condor(ks, spot, im, wl):
    cw, pw = wl
    if cw is None or pw is None or not (in_band(cw - spot, im) and in_band(spot - pw, im)):
        return None
    return condor(ks, spot, cw, pw)


def va_condor(ks, spot, im, vah, val):
    if vah is None or val is None or not val < spot < vah:
        return None
    if not (in_band(vah - spot, im) and in_band(spot - val, im)):
        return None
    up, dn = [k for k in ks if k >= vah], [k for k in ks if k <= val]
    if not up or not dn:
        return None
    return condor(ks, spot, min(up), max(dn))


def straddle(ks, spot):
    k = nearest(ks, spot, spot)
    return [(1, "C", k), (1, "P", k)]


def debit_spread(ks, spot, im, direction):
    k0 = nearest(ks, spot, spot)
    if direction > 0:
        k1 = nearest(ks, spot + im, spot)
        return [(1, "C", k0), (-1, "C", k1)] if k1 > k0 else None
    if direction < 0:
        k1 = nearest(ks, spot - im, spot)
        return [(1, "P", k0), (-1, "P", k1)] if k1 < k0 else None
    return None


def value_direction(spot, vah, val):
    if vah is None or val is None:
        return 0
    return 1 if spot > vah else (-1 if spot < val else 0)


def rv20(hist):
    return statistics.median(hist[-20:]) if len(hist) >= 20 else None


def same_days(ctrl, test):
    days = {r["d"] for r in test}
    return [r for r in ctrl if r["d"] in days]


def short(c):
    """'mean / t' of a cell, or na below 3 rows."""
    return f"{c['mean']*100:+.1f}%/t={c['t']:.2f}" if c.get("n", 0) >= 3 else "na"


def quantile(xs, q):
    xs = sorted(xs)
    return xs[int(q * (len(xs) - 1))] if xs else None


# ------------------------------------------------------------------ the algorithm
class OdteV2Spy(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2023, 1, 3)
        self.set_end_date(2025, 6, 30)
        self.set_cash(1_000_000)
        self.ev = {date(int(t[:4]), int(t[4:6]), int(t[6:8])): t[8:] for t in EVENTS.split(";")}
        self.spy = self.add_equity("SPY", Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
        self.subs, self.open_pos, self.rows, self.skips = {}, [], [], {}
        self.prev_session, self.day = None, {}
        self.bar_day, self.bars, self.base_close, self.last_close, self.va, self.open_px = None, [], None, None, None, None
        self.hist = {100 * h + m: [] for h, m in ENTRIES}
        self.entry_spot = {}
        dr, t = self.date_rules.every_day(self.spy), self.time_rules
        self.schedule.on(dr, t.at(9, 35), self.snapshot)
        for h, m in ENTRIES:
            self.schedule.on(dr, t.at(h - 1, 45), self.prep)
            self.schedule.on(dr, t.at(h, m), lambda hm=100 * h + m: self.enter(hm))
        self.schedule.on(dr, t.at(*EXIT_HM), self.exit_all)

    def _skip(self, why):
        self.skips[why] = self.skips.get(why, 0) + 1

    def on_data(self, data):
        if not data.bars.contains_key(self.spy):
            return
        b, d = data.bars[self.spy], self.time.date()
        if d != self.bar_day:  # roll: profile the session that just ended, based on the close before it
            if self.bar_day is not None and self.base_close:
                self.va = value_area(self.bars, prior_close=self.base_close)
            elif self.bar_day is not None:
                self.va = None
            if self.bar_day is not None:
                self.base_close = self.last_close
            self.bar_day, self.bars, self.open_px = d, [], b.open
        self.bars.append((b.high, b.low, b.close, b.volume))
        self.last_close = b.close

    def snapshot(self):
        today = self.time.date()
        prev = self.prev_session
        if prev is None:
            prev = today - timedelta(days=1)
            while prev.weekday() >= 5:
                prev -= timedelta(days=1)
        self.prev_session = today
        self.day = {"d": today, "gex": None, "q": None, "oi0": []}
        try:
            chain = list(self.option_chain(self.spy))
        except Exception:
            return self._skip("no_snapshot")
        und = next((float(c.underlying_last_price) for c in chain if getattr(c, "underlying_last_price", 0)), 0.0)
        snap, oi0 = [], []
        for c in chain:
            exp = c.expiry.date()
            if exp < today:
                continue
            g = c.greeks.gamma if getattr(c, "greeks", None) is not None else 0
            r = {"right": "C" if c.right == OptionRight.CALL else "P", "strike": float(c.strike),
                 "t": (exp - prev).days / 365.0, "iv": float(getattr(c, "implied_volatility", 0) or 0),
                 "oi": float(getattr(c, "open_interest", 0) or 0), "days": (exp - today).days, "qc_gamma": float(g or 0)}
            snap.append(r)
            if exp == today:
                oi0.append(r)
        if und:
            uni = gex_universe(snap, und)
            self.day.update({"gex": net_gex(uni, und), "q": gamma_quality(uni, und)})
        self.day["oi0"] = oi0

    def prep(self):
        today, spot = self.time.date(), self.securities[self.spy].price
        if not spot:
            return
        for c in self.option_chain_provider.get_option_contract_list(self.spy, self.time):
            if c.id.date.date() != today or abs(c.id.strike_price - spot) > SUB_BAND:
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

    def _open(self, kind, legs, hm, base, debit):
        if legs is None:
            return self._skip(f"{kind}_{hm}_strikes")
        qs = {(r, k): self._q(r, k) for _, r, k in legs}
        if any(q is None or q[0] <= 0 or q[1] <= 0 for q in qs.values()):
            return self._skip(f"{kind}_{hm}_no_quote")
        if any(q[1] - q[0] > MAX_LEG_SPREAD for q in qs.values()):
            return self._skip(f"{kind}_{hm}_wide")
        mid = open_credit(legs, qs, 0.0)
        if (debit and mid >= 0) or (not debit and mid <= 0):
            return self._skip(f"{kind}_{hm}_no_credit")
        credits = [open_credit(legs, qs, f) - commission(legs) for f in FILLS]
        row = dict(base, kind=kind, legs=legs, credits=credits, risks=[max_risk(legs, c) for c in credits],
                   debit_im=(-mid / base["im"]) if debit and base["im"] else None)
        self.open_pos.append(row)

    def enter(self, hm):
        today = self.time.date()
        close = self.securities[self.spy].exchange.hours.get_next_market_close(self.time, False)
        if close.date() != today or (close.hour, close.minute) != (16, 0):
            return self._skip(f"{hm}_early_close")
        spot = self.securities[self.spy].price
        ks = sorted({k for r, k in self.subs if r == "C"} & {k for r, k in self.subs if r == "P"})
        if not spot or not ks:
            return self._skip(f"{hm}_no_chain")
        self.entry_spot[hm] = spot
        k0 = nearest(ks, spot, spot)
        qc, qp = self._q("C", k0), self._q("P", k0)
        if not qc or not qp or min(qc + qp) <= 0:
            return self._skip(f"{hm}_atm_quote")
        im = (qc[0] + qc[1]) / 2 + (qp[0] + qp[1]) / 2
        day = self.day if self.day.get("d") == today else {"gex": None, "q": None, "oi0": []}
        flag = day["q"] is None or not (day["q"] <= GAMMA_FLAG) or day["gex"] is None
        rv = rv20(self.hist[hm])
        base = {"d": today, "hm": hm, "label": self.ev.get(today, "none"), "im": im, "gex": day["gex"],
                "flag": flag, "ratio": (im / rv) if rv else None}
        va = self.va or {}
        if hm == 1000:
            self._open("STR", straddle(ks, spot), hm, base, True)
            vd = value_direction(spot, va.get("vah"), va.get("val"))
            if vd:
                self._open("DSV", debit_spread(ks, spot, im, vd), hm, base, True)
            mv = spot - self.open_px if self.open_px else 0
            if mv:
                self._open("DSM", debit_spread(ks, spot, im, 1 if mv > 0 else -1), hm, base, True)
            return
        oi0 = day["oi0"]
        self._open("IF_ATM", atm_fly(ks, spot), hm, base, False)
        self._open("IC1", ic1(ks, spot, im), hm, base, False)
        kp = max_oi_strike(oi0, spot) if oi0 else None
        if kp is not None and abs(kp - spot) <= PIN_MAX_IM * im:
            self._open("IF_PIN", pin_fly(ks, spot, kp, im), hm, base, False)
        wl = walls(oi0, spot) if oi0 else (None, None)
        if wl[0] is not None and wl[1] is not None and in_band(wl[0] - spot, im) and in_band(spot - wl[1], im):
            self._open("IC_WALL", wall_condor(ks, spot, im, wl), hm, base, False)
        if va and va.get("val", 1e9) < spot < va.get("vah", -1e9) and in_band(va["vah"] - spot, im) \
                and in_band(spot - va["val"], im):
            self._open("IC_VA", va_condor(ks, spot, im, va["vah"], va["val"]), hm, base, False)

    def exit_all(self):
        s1555 = self.securities[self.spy].price
        for hm, s0 in self.entry_spot.items():
            if s1555 and s0:
                self.hist[hm].append(abs(s1555 - s0))
        self.entry_spot = {}
        for p in self.open_pos:
            qs = {(r, k): self._q(r, k) for _, r, k in p["legs"]}
            if any(q is None for q in qs.values()):
                self._skip("exit_missing_quote")
                continue
            qs = {key: (max(q[0], 0.0), max(q[1], q[0], 0.0)) for key, q in qs.items()}
            p["T"] = [close_cash(p["legs"], qs, f) - commission(p["legs"]) for f in FILLS]
            self.rows.append(p)
        self.open_pos = []
        for c in self.subs.values():
            try:
                self.remove_option_contract(c)
            except Exception:
                pass
        self.subs = {}

    # -------------------------------------------------------------- statistics
    def _xs(self, rows, fi):
        return [(p["d"], (p["credits"][fi] + p["T"][fi]) / p["risks"][fi], p["credits"][fi] + p["T"][fi],
                 p["risks"][fi]) for p in sorted(rows, key=lambda p: p["d"])]

    def on_end_of_algorithm(self):
        stat = {}
        rich = {}
        for hm in (1200, 1400):
            r23 = [p["ratio"] for p in self.rows if PRE[0] <= p["d"] <= PRE[1] and p["kind"] == "IF_ATM"
                   and p["hm"] == hm and p["ratio"] is not None and p["label"] == "none"]
            rich[hm] = quantile(r23, RICH_Q) if len(r23) >= 20 else None
            stat[f"RS-I.p67.{hm}"] = f"thr={rich[hm]} from 2023 n={len(r23)}" if rich[hm] else f"thr=none 2023 n={len(r23)}"
        for win, (lo, hi) in (("DISC", DISC), ("PRE", PRE)):
            ok = [p for p in self.rows if lo <= p["d"] <= hi and p["label"] == "none"]
            sel = lambda kind, hm: [p for p in ok if p["kind"] == kind and p["hm"] == hm]  # noqa: E731
            cells = []
            for hm in (1200, 1400):
                t = sel("IF_PIN", hm); cells.append(("RS-P", hm, t, same_days(sel("IF_ATM", hm), t)))
                t = sel("IC_WALL", hm); cells.append(("RS-W", hm, t, same_days(sel("IC1", hm), t)))
                t = sel("IC_VA", hm); cells.append(("RS-V", hm, t, same_days(sel("IC1", hm), t)))
                thr = rich[hm]
                t = [p for p in sel("IF_ATM", hm) if thr is not None and p["ratio"] is not None and p["ratio"] >= thr]
                cells.append(("RS-I", hm, t, sel("IF_ATM", hm)))
            unf = [p for p in sel("STR", 1000) if not p["flag"]]
            cells.append(("BO-G", 1000, [p for p in unf if p["gex"] < 0], unf))
            cells.append(("BO-V", 1000, sel("DSV", 1000), sel("DSM", 1000)))
            for name, hm, test, ctrl in cells:
                a, c = cell(self._xs(test, BAR_FILL)), cell(self._xs(ctrl, BAR_FILL))
                wt = welch_t(a, c)
                if win == "DISC":
                    stat[f"{name}.{hm}"] = fmt(a)
                    a0, a2 = cell(self._xs(test, 0)), cell(self._xs(test, 2))
                    extra = (f" debit/IM med={statistics.median(p['debit_im'] for p in test):.2f}"
                             if name.startswith("BO") and test else "")
                    stat[f"{name}.{hm}.x"] = (f"ctrl n={c.get('n', 0)} {short(c)} welch={wt:.2f} | "
                                              f"f0 {short(a0)} f25 {short(a2)}{extra}")
                else:
                    stat[f"PRE.{name}.{hm}"] = f"n={a.get('n', 0)} {short(a)} ctrl {short(c)} welch={wt:.2f}"
        disc = [p for p in self.rows if DISC[0] <= p["d"] <= DISC[1]]
        stat["DISC.rows"] = " ".join(f"{k}={sum(1 for p in disc if p['kind'] == k)}"
                                     for k in ("STR", "DSV", "DSM", "IF_ATM", "IC1", "IF_PIN", "IC_WALL", "IC_VA"))
        stat["skips"] = ",".join(f"{k}={v}" for k, v in sorted(self.skips.items()))
        for k, v in stat.items():
            self.set_runtime_statistic(k, (v or "none")[:199])
