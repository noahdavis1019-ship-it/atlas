# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: R3, the variance premium after fear spikes.
# Pre-registered with the head of desk 2026-12-20 (approved 06:54 UTC); this header and bar committed before
# any run. Reason: the variance premium (implied over realized) is richest right after a fear spike, so a
# short put spread sold then should beat the same spread sold on an ordinary day.
# Signal: CBOE VIX daily close >= 1.20 x its 20-day average (closes t-19..t). X = 20% fixed before data: VIX
#   daily changes run ~5-8%, so 20% above its own month marks a real spike (~5-8% of days, estimated).
#   Timing: the CBOE daily close is not known at 15:45, so a spike at close t is entered at 15:45 on t+1
#   (stated before the run). Overlapping entries allowed: every qualifying day enters one spread.
# Vehicle (exactly edge_rsi2_options V2): SPY bull put credit spread, nearest listed expiry with 14..30 DTE,
#   short put with Black-Scholes delta nearest -0.30 (IV from the mid, r = 5%), long put nearest short x 0.97.
#   One spread = 1 unit of risk = width - credit. Exit at 15:45 after 10 sessions, or on the expiry day if
#   that comes first.
# CONTROL (a gate): the identical spread entered at 15:45 EVERY session, same exit.
# Fills: mid +/- 10% and +/- 25% of each leg's bid-ask, $0.65/contract/side. Skip (counted) on no bid or a
#   spread > 20% of mid at entry; exit leg with no bid -> intrinsic, counted.
# BAR (pre-registered) at 10% fills: event n >= 30, mean return on risk > 0, t_wk >= 2 (clustered by entry
#   week), both halves positive (2022-12..2024-11 / 2024-12..2026-11), AND Welch t (event vs control) >= 2.
# Window 2022-12-01..2026-11-30. Runtime statistics only. Research only: runs on QuantConnect, never on Atlas.
from AlgorithmImports import *
import math, statistics

SPIKE = 1.20
VIX_MA = 20
HOLD = 10
DTE_MIN, DTE_MAX = 14, 30
PUT_DELTA, PUT_WIDTH, PUT_BAND = -0.30, 0.97, 0.88
R_FREE = 0.05
MAX_SPR = 0.20
COMM = 0.65 / 100
SLIPS = (0.10, 0.25)
H1_END = date(2024, 11, 30)
P2_START = date(2025, 7, 1)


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


class VrpAfterSpikes(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 11, 1)   # one month of VIX history before the first entry
        self.set_end_date(2026, 11, 30)
        self.set_cash(1_000_000)
        self.spy = self.add_equity("SPY", Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
        self.vix = self.add_data(CBOE, "VIX", Resolution.DAILY).symbol
        self.vix_closes = []           # (date of the close, value)
        self.open, self.rows, self.cnt = [], [], {}
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.before_market_close(self.spy, 30), self.screen)
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.before_market_close(self.spy, 15), self.decide)
        self.subs = []

    def _n(self, k, by=1):
        self.cnt[k] = self.cnt.get(k, 0) + by

    def on_data(self, data):
        if data.contains_key(self.vix):
            v = data[self.vix].value
            if v and v > 0:
                self.vix_closes.append((self.time.date(), float(v)))

    def _spike_yesterday(self):
        vs = [v for _, v in self.vix_closes]
        if len(vs) < VIX_MA:
            return None
        return vs[-1] >= SPIKE * (sum(vs[-VIX_MA:]) / VIX_MA)

    def screen(self):
        self.subs = []
        if self.time.date() < date(2022, 12, 1):
            return
        spot = self.securities[self.spy].price
        if not spot:
            return
        today = self.time.date()
        chain = self.option_chain_provider.get_option_contract_list(self.spy, self.time)
        exps = sorted({x.id.date.date() for x in chain if DTE_MIN <= (x.id.date.date() - today).days <= DTE_MAX})
        if not exps:
            self._n("NoExpiry"); return
        self.exp = exps[0]
        for x in chain:
            if x.id.date.date() == self.exp and x.id.option_right == OptionRight.PUT and spot * PUT_BAND <= x.id.strike_price <= spot:
                try:
                    self.add_option_contract(x, Resolution.MINUTE)
                    self.subs.append(x)
                except Exception:
                    self._n("AddFail")

    def _entry(self, spot):
        T = max((self.exp - self.time.date()).days, 0) / 365.0
        puts = {x.id.strike_price: x for x in self.subs}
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
        if not best:
            return None, "NoShortPut"
        a = puts[best[1]]
        b = puts[min(puts, key=lambda k: abs(k - best[1] * PUT_WIDTH))]
        if a == b:
            return None, "SameStrike"
        sa, sb = self.securities[a], self.securities[b]
        if not (leg_ok(sa) and leg_ok(sb)):
            return None, "EntrySpread"
        width = a.id.strike_price - b.id.strike_price
        px = {}
        for k in SLIPS:
            credit = sell(sa, k) - buy(sb, k) - 2 * COMM
            if width - credit <= 0:
                return None, "BadRisk"
            px[k] = (credit, width - credit)
        return {"legs": (a, b), "px": px, "exp": self.exp}, None

    def _val(self, x, side, k, spot):
        s = self.securities[x]
        if s.bid_price > 0 and s.ask_price > 0:
            return buy(s, k) if side == "buy" else sell(s, k)
        self._n("ExitIntrinsic")
        return max(x.id.strike_price - spot, 0.0)

    def decide(self):
        today = self.time.date()
        spot = self.securities[self.spy].price
        still, keep, gone = [], set(), set()
        for p in self.open:
            p["age"] += 1
            if p["age"] >= HOLD or today >= p["exp"]:
                a, b = p["legs"]
                r = {"kind": p["kind"], "d": p["d0"]}
                for k in SLIPS:
                    credit, risk = p["px"][k]
                    cost = self._val(a, "buy", k, spot) - self._val(b, "sell", k, spot) + 2 * COMM
                    r[k] = (credit - cost) / risk
                self.rows.append(r)
                gone.update(p["legs"])
            else:
                still.append(p)
                keep.update(p["legs"])
        self.open = still
        if self.subs and spot:
            spike = self._spike_yesterday()
            if spike is None:
                self._n("NoVixHistory")
            else:
                pos, why = self._entry(spot)
                if pos is None:
                    self._n(f"Skip.{why}")
                else:
                    kinds = ["C"] + (["E"] if spike else [])
                    for kind in kinds:
                        q = dict(pos, kind=kind, d0=today, age=0)
                        self.open.append(q)
                        keep.update(q["legs"])
                    if spike:
                        self._n("SpikeEntries")
        for x in set(self.subs) | gone:   # unsubscribe anything no open position still uses
            if x not in keep:
                try:
                    self.remove_option_contract(x)
                except Exception:
                    pass
        self.subs = []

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

    @staticmethod
    def _welch(a, b):
        if a.get("n", 0) < 3 or b.get("n", 0) < 3:
            return float("nan")
        se = math.sqrt(statistics.variance(a["vals"]) / a["n"] + statistics.variance(b["vals"]) / b["n"])
        return (a["mean"] - b["mean"]) / se if se > 0 else float("nan")

    def on_end_of_algorithm(self):
        rows = sorted(self.rows, key=lambda r: r["d"])
        cells = {}
        for kind in ("E", "C"):
            for k in SLIPS:
                xs = [(r["d"], r[k]) for r in rows if r["kind"] == kind]
                c = self._cell(xs)
                c["vals"] = [v for _, v in xs]
                cells[(kind, k)] = c
                self._put(f"{kind}.ror{int(k * 100)}", c)
        e, c = cells[("E", 0.10)], cells[("C", 0.10)]
        w = self._welch(e, c)
        self.set_runtime_statistic("WelchT.E_vs_C.ror10", f"{w:.2f}")
        self.set_runtime_statistic("WelchT.E_vs_C.ror25", f"{self._welch(cells[('E', 0.25)], cells[('C', 0.25)]):.2f}")
        ok = (e.get("n", 0) >= 30 and e["mean"] > 0 and e["t"] >= 2 and e["h1"] > 0 and e["h2"] > 0 and w >= 2)
        self.set_runtime_statistic("BAR", "PASS" if ok else "FAIL")
        self.set_runtime_statistic("counts", ",".join(f"{k}={v}" for k, v in sorted(self.cnt.items())))
