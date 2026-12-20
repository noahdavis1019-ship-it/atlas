# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: R2, fear relief on the VIX term structure.
# Pre-registered with the head of desk 2026-12-20 (approved 06:54 UTC; power count first); this header and bar
# committed before any run.
# Signal: CBOE VIX < VIX3M at close t, after VIX > VIX3M at close t-1 (backwardation flips back to contango).
#   Timing: the CBOE closes are not known at 15:45, so a flip at close t is entered at 15:45 on t+1.
# Trade: long SPY for N = 10 sessions (exit at 15:45 on the 10th session after entry), 10 bps round trip.
#   N fixed before data: relief after a spike is the decay of the spike, VIX's mean-reversion half-life is
#   ~1-3 weeks, and 10 matches the RSI(2) hold cap. One position at a time; flips during a hold are counted
#   (FlipsWhileHeld) and ignored.
# POWER FIRST: Flips and FlipsTraded are reported before anything else. VIX3M missing from QC's CBOE data ->
#   VIX3M_points = 0 and the verdict is "no data".
# BAR (pre-registered): n >= 10, else "UNDERPOWERED" (no verdict). Otherwise mean > 0, t_wk >= 2, both halves
#   positive (2022-12..2024-11 / 2024-12..2026-11). Context: per-trade drift benchmark (SPY's mean daily
#   return over the window x 10).
# The V2 put credit vehicle runs only if this passes (separate file).
# Window 2022-12-01..2026-11-30. Runtime statistics only. Research only: runs on QuantConnect, never on Atlas.
from AlgorithmImports import *
import math, statistics

HOLD = 10
COST = 0.0010
H1_END = date(2024, 11, 30)
P2_START = date(2025, 7, 1)


class VixTermRelief(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 11, 1)   # term-structure state before the first possible entry
        self.set_end_date(2026, 11, 30)
        self.set_cash(1_000_000)
        self.spy = self.add_equity("SPY", Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
        self.v = {n: self.add_data(CBOE, n, Resolution.DAILY).symbol for n in ("VIX", "VIX3M")}
        self.last = {}      # name -> {date: close}
        self.held, self.rows, self.cnt, self.px = None, [], {}, []
        self.pending = False
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.before_market_close(self.spy, 15), self.decide)

    def _n(self, k, by=1):
        self.cnt[k] = self.cnt.get(k, 0) + by

    def on_data(self, data):
        for n, sym in self.v.items():
            if data.contains_key(sym) and data[sym].value and data[sym].value > 0:
                self.last.setdefault(n, {})[data[sym].end_time.date()] = float(data[sym].value)
                self._n(f"{n}_points")
        days = sorted(set(self.last.get("VIX", {})) & set(self.last.get("VIX3M", {})))
        if len(days) >= 2 and days[-1] != getattr(self, "_seen", None):
            self._seen = days[-1]
            a, b = days[-2], days[-1]
            back_prev = self.last["VIX"][a] > self.last["VIX3M"][a]
            cont_now = self.last["VIX"][b] < self.last["VIX3M"][b]
            if back_prev and cont_now and b >= date(2022, 11, 30):
                self._n("Flips")
                if self.held is not None:
                    self._n("FlipsWhileHeld")
                else:
                    self.pending = True

    def decide(self):
        px = self.securities[self.spy].price
        if px > 0 and self.time.date() >= date(2022, 12, 1):
            self.px.append(px)
        if self.held is not None:
            self.held["age"] += 1
            if self.held["age"] >= HOLD:
                self.rows.append({"d": self.held["d0"], "ret": px / self.held["px0"] - 1 - COST})
                self.held = None
        if self.pending and self.held is None and px > 0 and self.time.date() >= date(2022, 12, 1):
            self.held = {"d0": self.time.date(), "px0": px, "age": 0}
            self._n("FlipsTraded")
        self.pending = False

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
        self.set_runtime_statistic(name, f"n={c['n']} mean={c['mean']*100:+.3f}% med={c['med']*100:+.3f}% "
                                   f"t_wk={c['t']:.2f}/{c['weeks']}w h1={c['h1']*100:+.3f}% h2={c['h2']*100:+.3f}% "
                                   f"p2={c['p2']*100:+.3f}% worst={c['worst']*100:+.2f}% maxDD={c['dd']*100:.2f}%u")

    def on_end_of_algorithm(self):
        if self.held is not None:
            self._n("OpenAtEnd")
            self.rows.append({"d": self.held["d0"], "ret": self.securities[self.spy].price / self.held["px0"] - 1 - COST})
        self.set_runtime_statistic("POWER", f"flips={self.cnt.get('Flips', 0)} traded={self.cnt.get('FlipsTraded', 0)} "
                                   f"VIX3M_points={self.cnt.get('VIX3M_points', 0)}")
        rows = sorted(self.rows, key=lambda r: r["d"])
        c = self._cell([(r["d"], r["ret"]) for r in rows])
        self._put("R2.spy10", c)
        if self.px and len(self.px) > 1:
            drift = (self.px[-1] / self.px[0]) ** (1.0 / (len(self.px) - 1)) - 1
            self._put("R2.edge_vs_drift", self._cell([(r["d"], r["ret"] - drift * HOLD) for r in rows]))
        if self.cnt.get("VIX3M_points", 0) == 0:
            verdict = "NO DATA (VIX3M)"
        elif c.get("n", 0) < 10:
            verdict = "UNDERPOWERED"
        else:
            verdict = "PASS" if (c["mean"] > 0 and c["t"] >= 2 and c["h1"] > 0 and c["h2"] > 0) else "FAIL"
        self.set_runtime_statistic("BAR", verdict)
        self.set_runtime_statistic("counts", ",".join(f"{k}={v}" for k, v in sorted(self.cnt.items())))
