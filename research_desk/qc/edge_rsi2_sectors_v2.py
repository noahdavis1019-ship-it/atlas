# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: R1 VEHICLE step. The V2 bull put credit spread on the
# R1 signals (RSI(2) v2 on XLF/XLE/XLK/SMH/XLV/TLT; qc/edge_rsi2_sectors.py passed its bar, run 50594058551,
# n=190, +0.439%, t_wk 2.51). Pre-registered with R1 (head of desk 2026-12-20: "then V2 only if that passes");
# this header and bar committed before any run.
# Code: qc/edge_rsi2_options.py unchanged except ETFS and VEH = ("V2",). Signal, adjusted-close handling,
#   15:30 pre-subscription, V2 selection (short put at BS delta nearest -0.30, long at x0.97, 14..30 DTE),
#   fills (10% / 25% of the spread, $0.65/contract) and statistics are that file's.
# BAR (the options test's, pre-registered): V2 at 10% fills, ETFs pooled: n >= 60, mean return on risk > 0,
#   t_wk >= 2, both halves positive (2022-12..2024-11 / 2024-12..2026-11).
# Added (head of desk, after R1's SMH concentration): pooled and EX-SMH cells for V2 and for the underlying
#   ETF return over the same entry/exit (raw, minus 10 bps), so the ex-SMH t is exact. Context, not gated.
# Window 2022-12-01..2026-11-30. Runtime statistics only. Research only: runs on QuantConnect, never on Atlas.
from AlgorithmImports import *
import math, statistics
import numpy as np

ETFS = ["XLF", "XLE", "XLK", "SMH", "XLV", "TLT"]
NARROW = {e: 1.0 for e in ETFS}  # unused here (N1/N2 are not run); kept so the shared code runs
RSI_IN, TREND, EXIT_SMA, MAX_HOLD = 10, 200, 5, 10          # v2, unchanged
CAND_RSI = 20        # 15:30 pre-subscription screen: wider than RSI_IN so 15:45 signals have quotes
DTE_MIN, DTE_MAX = 14, 30
OTM_CALL = 1.03      # V1 short call
PUT_DELTA = -0.30    # V2 short put
PUT_WIDTH = 0.97     # V2 long put = short strike x 0.97
PUT_BAND = 0.88      # puts subscribed from spot x 0.88 to spot: covers the long legs
R_FREE = 0.05
MAX_SPR = 0.20
COMM = 0.65 / 100
SLIPS = (0.10, 0.25)
H1_END = date(2024, 11, 30)
P2_START = date(2025, 7, 1)
VEH = ("V2",)


def rsi(x, n):
    d = np.diff(x[-60:])
    up, dn = np.clip(d, 0, None), np.clip(-d, 0, None)
    au, ad = up[:n].mean(), dn[:n].mean()
    for u, w in zip(up[n:], dn[n:]):
        au, ad = (au * (n - 1) + u) / n, (ad * (n - 1) + w) / n
    return 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)


def ncdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def bs(S, K, T, v, call):
    if T <= 0 or v <= 0:
        return max(S - K, 0.0) if call else max(K - S, 0.0)
    d1 = (math.log(S / K) + (R_FREE + 0.5 * v * v) * T) / (v * math.sqrt(T))
    d2 = d1 - v * math.sqrt(T)
    if call:
        return S * ncdf(d1) - K * math.exp(-R_FREE * T) * ncdf(d2)
    return K * math.exp(-R_FREE * T) * ncdf(-d2) - S * ncdf(-d1)


def bs_delta(S, K, T, v, call):
    d1 = (math.log(S / K) + (R_FREE + 0.5 * v * v) * T) / (v * math.sqrt(T))
    return ncdf(d1) if call else ncdf(d1) - 1.0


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


class EdgeRsi2SectorsV2(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 12, 1)
        self.set_end_date(2026, 11, 30)
        self.set_cash(1_000_000)
        self.eq = {e: self.add_equity(e, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
                   for e in ETFS}
        self.held = {}      # etf -> position dict
        self.cand = {}      # etf -> {"exp": date, "contracts": [Symbol]} pre-subscribed today
        self.rows = []
        self.cnt = {}
        spy = self.eq["XLF"]
        self.schedule.on(self.date_rules.every_day(spy), self.time_rules.before_market_close(spy, 30), self.screen)
        self.schedule.on(self.date_rules.every_day(spy), self.time_rules.before_market_close(spy, 15), self.decide)

    def _n(self, k, by=1):
        self.cnt[k] = self.cnt.get(k, 0) + by

    # ------------------------------------------------------------------ signal (v2, adjusted closes)
    def _closes(self, e):
        sym = self.eq[e]
        px = self.securities[sym].price
        if px <= 0:
            return None
        try:
            ha = self.history(sym, TREND + 5, Resolution.DAILY, data_normalization_mode=DataNormalizationMode.ADJUSTED)
            hr = self.history(sym, 3, Resolution.DAILY, data_normalization_mode=DataNormalizationMode.RAW)
            if hr.index[-1][-1].date() == self.time.date():
                hr = hr.iloc[:-1]
            fac = None
        except Exception:
            ha, fac = self.history(sym, TREND + 5, Resolution.DAILY), 1.0
            self._n("SignalRawFallback")
        if ha is None or len(ha) < TREND:
            return None
        if ha.index[-1][-1].date() == self.time.date():
            ha = ha.iloc[:-1]
        if fac is None:
            fac = float(ha["close"].values[-1]) / float(hr["close"].values[-1])
        return np.append(ha["close"].values, px * fac)

    # ------------------------------------------------------------------ 15:30 candidates -> subscribe
    def screen(self):
        self.cand = {}
        today = self.time.date()
        for e in ETFS:
            if e in self.held:
                continue
            c = self._closes(e)
            if c is None or not (c[-1] > c[-TREND:].mean() and rsi(c, 2) < CAND_RSI):
                continue
            sym = self.eq[e]
            spot = self.securities[sym].price
            chain = self.option_chain_provider.get_option_contract_list(sym, self.time)
            exps = sorted({x.id.date.date() for x in chain if DTE_MIN <= (x.id.date.date() - today).days <= DTE_MAX})
            if not exps:
                self._n(f"{e}.NoExpiry"); continue
            exp = exps[0]
            ks = [x for x in chain if x.id.date.date() == exp]
            calls = [x for x in ks if x.id.option_right == OptionRight.CALL
                     and spot * 0.98 <= x.id.strike_price <= spot * 1.05 + NARROW[e]]
            puts = [x for x in ks if x.id.option_right == OptionRight.PUT and spot * PUT_BAND <= x.id.strike_price <= spot]
            subs = []
            for x in calls + puts:
                try:
                    self.add_option_contract(x, Resolution.MINUTE)
                    subs.append(x)
                except Exception:
                    self._n("AddFail")
            self.cand[e] = {"exp": exp, "contracts": subs}

    def _drop(self, symbols, keep=()):
        for x in symbols:
            if x in keep:
                continue
            try:
                self.remove_option_contract(x)
            except Exception:
                pass

    # ------------------------------------------------------------------ 15:45 exits, then entries
    def decide(self):
        today = self.time.date()
        for e in ETFS:
            c = self._closes(e)
            if c is None:
                continue
            if e in self.held:
                p = self.held[e]
                p["age"] += 1
                if c[-1] > c[-EXIT_SMA:].mean() or p["age"] >= MAX_HOLD:
                    self._exit(e, p)
                    del self.held[e]
                continue
            if c[-1] > c[-TREND:].mean() and rsi(c, 2) < RSI_IN:
                self._n("Signals")
                if e not in self.cand:
                    self._n(f"{e}.LateSignal"); continue
                p = self._enter(e)
                if p:
                    self.held[e] = p
        for e, cd in self.cand.items():  # unsubscribe what no position uses
            keep = set()
            if e in self.held:
                for v in self.held[e]["veh"].values():
                    keep.update(v["legs"])
            self._drop(cd["contracts"], keep)
        self.cand = {}

    def _pick(self, e, cd, spot):
        T = max((cd["exp"] - self.time.date()).days, 0) / 365.0
        calls = {x.id.strike_price: x for x in cd["contracts"] if x.id.option_right == OptionRight.CALL}
        puts = {x.id.strike_price: x for x in cd["contracts"] if x.id.option_right == OptionRight.PUT}
        out = {}
        if calls:
            ka = min(calls, key=lambda k: abs(k - spot))
            out["V1"] = ("C", calls[ka], calls[min(calls, key=lambda k: abs(k - spot * OTM_CALL))])
            kn = min(calls, key=lambda k: abs(k - (ka + NARROW[e])))
            if abs(kn - ka - NARROW[e]) < 1e-6:
                out["N1"] = ("C", calls[ka], calls[kn])
        best = None
        for k, x in puts.items():
            s = self.securities[x]
            if not leg_ok(s):
                continue
            v = iv(mid(s), spot, k, T, False)
            if v is None:
                continue
            dd = abs(bs_delta(spot, k, T, v, False) - PUT_DELTA)
            if best is None or dd < best[0]:
                best = (dd, k)
        if best:
            ks = best[1]
            out["V2"] = ("P", puts[ks], puts[min(puts, key=lambda k: abs(k - ks * PUT_WIDTH))])
            kn = min(puts, key=lambda k: abs(k - (ks - NARROW[e])))
            if abs(ks - kn - NARROW[e]) < 1e-6:
                out["N2"] = ("P", puts[ks], puts[kn])
        return out, T

    def _enter(self, e):
        sym = self.eq[e]
        spot = self.securities[sym].price
        picks, T = self._pick(e, self.cand[e], spot)
        veh = {}
        for name in VEH:
            if name not in picks:
                self._n(f"{name}.NoStrikes"); continue
            kind, a, b = picks[name]       # call: a long, b short; put: a short, b long
            if a == b:
                self._n(f"{name}.SameStrike"); continue
            sa, sb = self.securities[a], self.securities[b]
            if not (leg_ok(sa) and leg_ok(sb)):
                self._n(f"{name}.EntrySpread"); continue
            va = iv(mid(sa), spot, a.id.strike_price, T, kind == "C")
            vb = iv(mid(sb), spot, b.id.strike_price, T, kind == "C")
            if va is None or vb is None:
                self._n(f"{name}.EntryIV"); continue
            da, db = bs_delta(spot, a.id.strike_price, T, va, kind == "C"), bs_delta(spot, b.id.strike_price, T, vb, kind == "C")
            width = abs(a.id.strike_price - b.id.strike_price)
            v = {"kind": kind, "legs": (a, b), "width": width, "delta": (da - db) if kind == "C" else (db - da), "px": {}}
            ok = True
            for k in SLIPS:
                if kind == "C":
                    debit = buy(sa, k) - sell(sb, k) + 2 * COMM
                    risk = debit
                else:
                    credit = sell(sa, k) - buy(sb, k) - 2 * COMM
                    debit, risk = -credit, width - credit
                if risk <= 0 or (kind == "C" and debit >= width):
                    ok = False
                v["px"][k] = (debit, risk)
            if not ok:
                self._n(f"{name}.BadRisk"); continue
            veh[name] = v
        if not veh:
            return None
        return {"etf": e, "d0": self.time.date(), "S0": spot, "age": 0, "veh": veh}

    def _leg_val(self, x, side, k, spot):
        s = self.securities[x]
        if s.bid_price > 0 and s.ask_price > 0:
            return sell(s, k) if side == "sell" else buy(s, k)
        self._n("ExitIntrinsic")
        K = x.id.strike_price
        return max(spot - K, 0.0) if x.id.option_right == OptionRight.CALL else max(K - spot, 0.0)

    def _exit(self, e, p):
        spot = self.securities[self.eq[e]].price
        etf_ret = spot / p["S0"] - 1
        for name, v in p["veh"].items():
            a, b = v["legs"]
            r = {"veh": name, "etf": e, "d": p["d0"], "etf_ret": etf_ret}
            for k in SLIPS:
                debit, risk = v["px"][k]
                if v["kind"] == "C":
                    val = self._leg_val(a, "sell", k, spot) - self._leg_val(b, "buy", k, spot) - 2 * COMM
                else:
                    val = -(self._leg_val(a, "buy", k, spot) - self._leg_val(b, "sell", k, spot)) - 2 * COMM
                pnl = val - debit
                r[k] = pnl / risk
                if k == 0.10:
                    r["risk_usd"] = risk * 100
                    r["notional_eq"] = pnl / (v["delta"] * p["S0"]) if v["delta"] > 0 else float("nan")
            self.rows.append(r)
        # V1/N1 share the long ATM call and V2/N2 the short put: price every vehicle first, then unsubscribe
        self._drop({x for v in p["veh"].values() for x in v["legs"]})

    # ------------------------------------------------------------------ statistics
    @staticmethod
    def _cell(xs):
        if len(xs) < 3:
            return {"n": len(xs)}
        vals = [v for _, v in xs]
        n, m = len(vals), sum(vals) / len(vals)
        wk = {}
        for d, v in xs:
            kk = d.isocalendar()[:2]
            wk[kk] = wk.get(kk, 0.0) + (v - m)
        g = len(wk)
        se = math.sqrt(sum(u * u for u in wk.values()) * g / max(g - 1, 1)) / n if g > 1 else float("nan")
        avg = lambda a: sum(a) / len(a) if a else float("nan")
        h1 = [v for d, v in xs if d <= H1_END]
        h2 = [v for d, v in xs if d > H1_END]
        p2 = [v for d, v in xs if d >= P2_START]
        cum = peak = dd = 0.0
        for v in vals:
            cum += v
            peak = max(peak, cum)
            dd = min(dd, cum - peak)
        return {"n": n, "mean": m, "med": statistics.median(vals), "t": m / se if se and se > 0 else float("nan"),
                "weeks": g, "h1": avg(h1), "h2": avg(h2), "p2": avg(p2), "worst": min(vals), "dd": dd}

    def _put(self, name, c):
        if c.get("n", 0) < 3:
            self.set_runtime_statistic(name, f"n={c.get('n', 0)}"); return
        self.set_runtime_statistic(name, f"n={c['n']} mean={c['mean']*100:+.2f}% med={c['med']*100:+.2f}% "
                                   f"t_wk={c['t']:.2f}/{c['weeks']}w h1={c['h1']*100:+.2f}% h2={c['h2']*100:+.2f}% "
                                   f"p2={c['p2']*100:+.2f}% worst={c['worst']*100:+.1f}% maxDD={c['dd']:.2f}u")

    def on_end_of_algorithm(self):
        for e, p in list(self.held.items()):  # open at the end: marked, counted
            self._n("OpenAtEnd")
            self._exit(e, p)
        rows = sorted(self.rows, key=lambda r: r["d"])
        verdict = []
        for name in VEH:
            rs = [r for r in rows if r["veh"] == name]
            for k in SLIPS:
                c = self._cell([(r["d"], r[k]) for r in rs])
                self._put(f"{name}.ror{int(k * 100)}", c)
                if k == 0.10 and name in ("V1", "V2"):
                    ok = (c.get("n", 0) >= 60 and c["mean"] > 0 and c["t"] >= 2 and c["h1"] > 0 and c["h2"] > 0)
                    verdict.append(f"{name}={'PASS' if ok else 'FAIL'}")
            for e in ETFS:
                re_ = [r for r in rs if r["etf"] == e]
                self._put(f"{name}.ror10.{e}", self._cell([(r["d"], r[0.10]) for r in re_]))
                cap = sorted(r["risk_usd"] for r in re_)
                if cap:
                    self.set_runtime_statistic(f"{name}.capital.{e}", f"median=${cap[len(cap) // 2]:.0f} "
                                               f"p90=${cap[int(0.9 * (len(cap) - 1))]:.0f} "
                                               f"share<=200={sum(x <= 200 for x in cap) / len(cap):.0%}")
            if rs:
                avg = lambda a: sum(a) / len(a) if a else float("nan")
                ne = [r["notional_eq"] for r in rs if r["notional_eq"] == r["notional_eq"]]
                self.set_runtime_statistic(f"{name}.vs_futures", f"etf_ret={avg([r['etf_ret'] for r in rs])*100:+.3f}% "
                                           f"option_notional_eq={avg(ne)*100:+.3f}% n={len(rs)}")
        v2 = [r for r in rows if r["veh"] == "V2"]
        self._put("V2.ror10.exSMH", self._cell([(r["d"], r[0.10]) for r in v2 if r["etf"] != "SMH"]))
        self._put("ETF.ret.pooled", self._cell([(r["d"], r["etf_ret"] - 0.0010) for r in v2]))
        self._put("ETF.ret.exSMH", self._cell([(r["d"], r["etf_ret"] - 0.0010) for r in v2 if r["etf"] != "SMH"]))
        self.set_runtime_statistic("BAR", " ".join(verdict))
        self.set_runtime_statistic("counts", ",".join(f"{k}={v}" for k, v in sorted(self.cnt.items())))
