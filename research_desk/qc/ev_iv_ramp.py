# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: swing desk M6, the pre-earnings IV ramp
# (pre-registered with the head of desk, approved 2026-12-19 19:47 UTC with two edits; this header and bar
# committed before any run).
# Thesis: implied vol rises into a scheduled report faster than theta costs, so a long ATM straddle bought
# 10 sessions before the report and sold the session before it (never held through the release) pays.
# Distinct from event-desk test 1 (ev_earnings_iv.py), which held THROUGH the event.
# Windows (in ev_iv_ramp_win_a.py / _b.py, uploaded beside main.py; built from the every table
#   2026-12-19, discovery only):
#   EVENTS: SYM:entry:exit:report. report = first session the 8-K 2.02 results are public (earn_8k);
#     entry = 10 sessions before it, exit = 1 session before it. 240 tight-set names with the highest
#     median ADV20 (cutoff ~$282M), 1465 events. ASSUMES the report date is public at entry (as M2b /
#     E-dclose-d5.PREK; spot-check 5/10 confirmed, 0 failed, 5 unverified: tradeability unproven).
#   CONTROLS (a GATE, head of desk edit 1): same name, entry 25 sessions before the event's entry, 9-session
#     hold, no report within 5 sessions before its entry or inside it; 1197 controls (skips counted at
#     build: 182 before the window, 86 overlapping a prior report). Expiry: the standard monthly whose
#     days-to-expiry at entry is nearest the matched event's (similar DTE), and >= 5 days after the exit.
# Contract (events): the first standard monthly expiry (3rd-Friday) strictly after the report session;
#   ATM = listed strike nearest spot at entry; call + put held entry to exit. Skip (counted) when a leg has
#   no bid, a spread > 20% of mid at entry, no monthly expiry within 60 days, or the add fails.
# Fills: mid +/- 10% and +/- 25% of the bid-ask on every leg, both ways, $0.65/contract/side. Return on debit.
# Decomposition (mids, Black-Scholes, r = R_FREE, no dividends; IV solved per leg from the mid):
#   dIV = straddle IV at exit - at entry (vol points); vega P&L = entry vega x dIV; theta paid = sum over
#   the hold of the previous mark's theta x calendar days elapsed; residual = mid P&L - vega - theta
#   (the delta/gamma path). All as % of the entry mid debit.
# BAR (pre-registered): event straddle at 10% fills: n >= 100, mean > 0, t_wk >= 2 (clustered by entry
#   week), both halves (entries 2024-01..09 / 2024-10..2025-06) positive, AND event beats the non-event
#   control by Welch t >= 2 at 10% fills. 25% fills reported, not gated.
# CONTEXT (edit 2, not a gate): the event result split by the sign of the underlying's move over the hold
#   (would the PREK run-up have paid?).
# Window: 2024-01..2025-06 only; the backtest ENDS 2025-06-30, so validation/holdout are never read.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import math, statistics

R_FREE = 0.05        # flat; 2024-25 T-bill ~4.3-5.4%, a 1pt error moves 9-session theta negligibly
MAX_SPR = 0.20       # same skip rule as ev_earnings_iv
COMM = 0.65 / 100    # per share per leg per side
SLIPS = (0.10, 0.25)
MAX_EXP_DAYS = 60
CRASH = (date(2025, 3, 1), date(2025, 4, 30))
H1_END = date(2024, 9, 30)
# Windows live in two plain-text data modules uploaded beside main.py (run_qc SHARED): QC refuses
# files over 64,000 characters (run 50533776049) and compressed or encoded data (run 50534637517).
from ev_iv_ramp_win_a import EVENTS
from ev_iv_ramp_win_b import CONTROLS


def _d(s):
    return date(int(s[:4]), int(s[4:6]), int(s[6:8]))


def _parse(toks, kind):
    out = []
    for tok in toks:
        s, en, ex, rep = tok.split(":")
        out.append({"s": s, "kind": kind, "entry": _d(en), "exit": _d(ex), "report": _d(rep)})
    return out


def _monthly(d):
    return d.weekday() == 4 and 15 <= d.day <= 21


def ncdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def npdf(x):
    return math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)


def bs(S, K, T, v, call):
    if T <= 0 or v <= 0:
        return max(S - K, 0.0) if call else max(K - S, 0.0)
    d1 = (math.log(S / K) + (R_FREE + 0.5 * v * v) * T) / (v * math.sqrt(T))
    d2 = d1 - v * math.sqrt(T)
    if call:
        return S * ncdf(d1) - K * math.exp(-R_FREE * T) * ncdf(d2)
    return K * math.exp(-R_FREE * T) * ncdf(-d2) - S * ncdf(-d1)


def greeks(S, K, T, v, call):
    """vega per 1.00 vol, theta per calendar day."""
    d1 = (math.log(S / K) + (R_FREE + 0.5 * v * v) * T) / (v * math.sqrt(T))
    d2 = d1 - v * math.sqrt(T)
    vega = S * npdf(d1) * math.sqrt(T)
    th = -S * npdf(d1) * v / (2 * math.sqrt(T))
    th += (-R_FREE * K * math.exp(-R_FREE * T) * ncdf(d2)) if call else (R_FREE * K * math.exp(-R_FREE * T) * ncdf(-d2))
    return vega, th / 365.0


def iv(price, S, K, T, call):
    lo, hi = 1e-4, 5.0
    if T <= 0 or price <= bs(S, K, T, lo, call) or price >= bs(S, K, T, hi, call):
        return None
    for _ in range(80):
        m = 0.5 * (lo + hi)
        if bs(S, K, T, m, call) > price:
            hi = m
        else:
            lo = m
    return 0.5 * (lo + hi)


def mid(s):
    return (s.bid_price + s.ask_price) / 2


def leg_ok(s):
    m = mid(s)
    return s.bid_price > 0 and s.ask_price > 0 and m > 0 and (s.ask_price - s.bid_price) / m <= MAX_SPR


def buy(s, k):
    return mid(s) + k * (s.ask_price - s.bid_price)


def sell(s, k):
    return mid(s) - k * (s.ask_price - s.bid_price)


class EvIvRamp(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2024, 1, 1)
        self.set_end_date(2025, 6, 30)
        self.set_cash(1_000_000)
        self.spy = self.add_equity("SPY", Resolution.MINUTE).symbol
        self.wins = _parse(EVENTS, "E") + _parse(CONTROLS, "C")
        ev_dte = {}
        for w in self.wins:
            if w["kind"] == "E":
                x = [w["report"] + timedelta(days=i) for i in range(1, MAX_EXP_DAYS + 1)]
                exp = next((d for d in x if _monthly(d)), None)
                w["exp_target"] = exp
                if exp:
                    ev_dte[(w["s"], w["report"])] = (exp - w["entry"]).days
        for w in self.wins:
            if w["kind"] == "C":
                dte = ev_dte.get((w["s"], w["report"]))
                cands = [w["exit"] + timedelta(days=i) for i in range(5, 120)]
                cands = [d for d in cands if _monthly(d)]
                w["exp_target"] = (min(cands, key=lambda d: abs((d - w["entry"]).days - dte))
                                   if (dte and cands) else None)
        self.eq = {}
        for s in sorted({w["s"] for w in self.wins}):
            try:
                self.eq[s] = self.add_equity(s, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
            except Exception as ex:  # rule 7: one bad name must not end the run
                self.debug(f"no equity {s}: {ex}")
        self.by_entry = {}
        for w in self.wins:
            self.by_entry.setdefault(w["entry"], []).append(w)
        self.pending, self.open, self.rows, self.skips = [], [], [], {}
        t = self.time_rules
        self.schedule.on(self.date_rules.every_day(self.spy), t.before_market_close(self.spy, 30), self.pick)
        self.schedule.on(self.date_rules.every_day(self.spy), t.before_market_close(self.spy, 5), self.mark)

    def _skip(self, why):
        self.skips[why] = self.skips.get(why, 0) + 1

    def pick(self):
        self.pending = []
        for w in self.by_entry.get(self.time.date(), []):
            sym = self.eq.get(w["s"])
            if sym is None:
                self._skip(w["kind"] + ".no_equity"); continue
            if w["exp_target"] is None:
                self._skip(w["kind"] + ".no_monthly"); continue
            spot = self.securities[sym].price
            if not spot:
                self._skip(w["kind"] + ".no_spot"); continue
            chain = [c for c in self.option_chain_provider.get_option_contract_list(sym, self.time)
                     if c.id.date.date() == w["exp_target"]]
            if not chain:
                self._skip(w["kind"] + ".expiry_not_listed"); continue
            k = min({c.id.strike_price for c in chain}, key=lambda x: abs(x - spot))
            legs = {("C" if c.id.option_right == OptionRight.CALL else "P"): c for c in chain if c.id.strike_price == k}
            if set(legs) != {"C", "P"}:
                self._skip(w["kind"] + ".no_atm_pair"); continue
            try:
                for c in legs.values():
                    self.add_option_contract(c, Resolution.MINUTE)
            except Exception:
                self._skip(w["kind"] + ".add_fail"); continue
            w.update(sym=sym, K=k, legs=legs)
            self.pending.append(w)

    def _T(self, w):
        return max((w["exp_target"] - self.time.date()).days, 0) / 365.0 + 0.5 / 365.0

    def _ivs(self, w):
        S = self.securities[w["sym"]].price
        c, p = self.securities[w["legs"]["C"]], self.securities[w["legs"]["P"]]
        if not (S and leg_ok(c) and leg_ok(p)):
            return None
        T = self._T(w)
        vc, vp = iv(mid(c), S, w["K"], T, True), iv(mid(p), S, w["K"], T, False)
        if vc is None or vp is None:
            return None
        gc, gp = greeks(S, w["K"], T, vc, True), greeks(S, w["K"], T, vp, False)
        return {"S": S, "iv": 0.5 * (vc + vp), "vega": gc[0] + gp[0], "theta": gc[1] + gp[1], "mid": mid(c) + mid(p)}

    def mark(self):
        today = self.time.date()
        still = []
        for w in self.open:
            g = self._ivs(w)
            if g is not None:
                w["theta_paid"] += w["theta_prev"] * (today - w["last"]).days
                w["theta_prev"], w["last"] = g["theta"], today
            if today < w["exit"]:
                still.append(w); continue
            c, p = self.securities[w["legs"]["C"]], self.securities[w["legs"]["P"]]
            if not (c.bid_price > 0 and p.bid_price > 0):
                self._skip(w["kind"] + ".no_exit_bid")
            else:
                r = {"kind": w["kind"], "d": w["entry"], "move": self.securities[w["sym"]].price / w["S0"] - 1}
                for k in SLIPS:
                    val = sell(c, k) + sell(p, k) - 2 * COMM
                    r[k] = (val - w["debit"][k]) / w["debit"][k]
                if g is not None:
                    pnl = g["mid"] - w["mid0"]
                    vpnl = w["vega0"] * (g["iv"] - w["iv0"])
                    r.update(div=(g["iv"] - w["iv0"]) * 100, vega=vpnl / w["mid0"], theta=w["theta_paid"] / w["mid0"],
                             resid=(pnl - vpnl - w["theta_paid"]) / w["mid0"])
                else:
                    self._skip(w["kind"] + ".no_exit_iv")
                self.rows.append(r)
            for leg in w["legs"].values():
                try:
                    self.remove_option_contract(leg)
                except Exception:
                    pass
        self.open = still
        for w in self.pending:
            c, p = self.securities[w["legs"]["C"]], self.securities[w["legs"]["P"]]
            if not (leg_ok(c) and leg_ok(p)):
                self._skip(w["kind"] + ".entry_spread"); continue
            g = self._ivs(w)
            if g is None:
                self._skip(w["kind"] + ".entry_iv"); continue
            w.update(S0=g["S"], iv0=g["iv"], vega0=g["vega"], mid0=g["mid"], theta_prev=g["theta"], last=today,
                     theta_paid=0.0, debit={k: buy(c, k) + buy(p, k) + 2 * COMM for k in SLIPS})
            self.open.append(w)
        self.pending = []

    # --------------------------------------------------------------- statistics
    @staticmethod
    def _cell(xs):
        if len(xs) < 3:
            return {"n": len(xs)}
        vals = [v for _, v in xs]
        n, m = len(vals), sum(vals) / len(vals)
        wk = {}
        for d, v in xs:
            k = d.isocalendar()[:2]
            wk[k] = wk.get(k, 0.0) + (v - m)
        g = len(wk)
        se = math.sqrt(sum(u * u for u in wk.values()) * g / max(g - 1, 1)) / n if g > 1 else float("nan")
        h1 = [v for d, v in xs if d <= H1_END]
        h2 = [v for d, v in xs if d > H1_END]
        exc = [v for d, v in xs if not (CRASH[0] <= d <= CRASH[1])]
        avg = lambda a: sum(a) / len(a) if a else float("nan")
        return {"n": n, "mean": m, "med": statistics.median(vals), "t": m / se if se and se > 0 else float("nan"),
                "weeks": g, "h1": avg(h1), "h2": avg(h2), "exc": avg(exc), "vals": vals}

    @staticmethod
    def _welch(a, b):
        if a.get("n", 0) < 3 or b.get("n", 0) < 3:
            return float("nan")
        se = math.sqrt(statistics.variance(a["vals"]) / a["n"] + statistics.variance(b["vals"]) / b["n"])
        return (a["mean"] - b["mean"]) / se if se > 0 else float("nan")

    def _put(self, name, c):
        if c.get("n", 0) < 3:
            self.set_runtime_statistic(name, f"n={c.get('n', 0)}"); return
        self.set_runtime_statistic(name, f"n={c['n']} mean={c['mean']*100:+.2f}% med={c['med']*100:+.2f}% "
                                   f"t_wk={c['t']:.2f}/{c['weeks']}w h1={c['h1']*100:+.2f}% h2={c['h2']*100:+.2f}% "
                                   f"exc={c['exc']*100:+.2f}%")

    def on_end_of_algorithm(self):
        cells = {}
        for kind in ("E", "C"):
            rows = [r for r in self.rows if r["kind"] == kind]
            for k in SLIPS:
                cells[(kind, k)] = self._cell([(r["d"], r[k]) for r in rows])
                self._put(f"{kind}.ret{int(k * 100)}", cells[(kind, k)])
            dec = [r for r in rows if "div" in r]
            if dec:
                avg = lambda key: sum(r[key] for r in dec) / len(dec)
                self.set_runtime_statistic(f"{kind}.decomp", f"n={len(dec)} dIV={avg('div'):+.2f}vp vega={avg('vega')*100:+.2f}% "
                                           f"theta={avg('theta')*100:+.2f}% resid={avg('resid')*100:+.2f}%")
        self.set_runtime_statistic("WelchT.E_vs_C.ret10", f"{self._welch(cells[('E', 0.10)], cells[('C', 0.10)]):.2f}")
        self.set_runtime_statistic("WelchT.E_vs_C.ret25", f"{self._welch(cells[('E', 0.25)], cells[('C', 0.25)]):.2f}")
        ev = [r for r in self.rows if r["kind"] == "E"]
        self._put("E.ret10.up_move", self._cell([(r["d"], r[0.10]) for r in ev if r["move"] > 0]))
        self._put("E.ret10.down_move", self._cell([(r["d"], r[0.10]) for r in ev if r["move"] <= 0]))
        e, c = cells[("E", 0.10)], cells[("C", 0.10)]
        ok = (e.get("n", 0) >= 100 and e["mean"] > 0 and e["t"] >= 2 and e["h1"] > 0 and e["h2"] > 0
              and self._welch(e, c) >= 2)
        self.set_runtime_statistic("BAR", "PASS" if ok else "FAIL")
        self.set_runtime_statistic("windows", f"E={sum(1 for w in self.wins if w['kind'] == 'E')} "
                                   f"C={sum(1 for w in self.wins if w['kind'] == 'C')} measured={len(self.rows)}")
        self.set_runtime_statistic("skips", ",".join(f"{k}={v}" for k, v in sorted(self.skips.items())))
