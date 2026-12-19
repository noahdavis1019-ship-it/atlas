# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: swing desk M6, the pre-earnings IV ramp
# (pre-registered with the head of desk, approved 2026-12-19 19:47 UTC with two edits; this header and bar
# committed before any run).
# Thesis: implied vol rises into a scheduled report faster than theta costs, so a long ATM straddle bought
# 10 sessions before the report and sold the session before it (never held through the release) pays.
# Distinct from event-desk test 1 (ev_earnings_iv.py), which held THROUGH the event.
# Windows (embedded below, built from the every table 2026-12-19, discovery only):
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
import base64, json, math, statistics, zlib

R_FREE = 0.05        # flat; 2024-25 T-bill ~4.3-5.4%, a 1pt error moves 9-session theta negligibly
MAX_SPR = 0.20       # same skip rule as ev_earnings_iv
COMM = 0.65 / 100    # per share per leg per side
SLIPS = (0.10, 0.25)
MAX_EXP_DAYS = 60
CRASH = (date(2025, 3, 1), date(2025, 4, 30))
H1_END = date(2024, 9, 30)
# Windows are zlib-compressed JSON {"E": events, "C": controls}, base64, so the file stays under QC's
# 64,000-character upload limit (the plain list was 97,833; QC refused run 50533776049).
_WINDOWS_B64 = (
    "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"
)
_W = json.loads(zlib.decompress(base64.b64decode(_WINDOWS_B64)).decode())
EVENTS, CONTROLS = _W["E"], _W["C"]


def _d(s):
    return date(int(s[:4]), int(s[4:6]), int(s[6:8]))


def _parse(txt, kind):
    out = []
    for tok in txt.split(";"):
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
