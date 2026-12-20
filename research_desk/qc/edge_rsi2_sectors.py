# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: R1, REPLICATION of the one rule that passed
# (qc/edge_rsi2_futures.py v2: index micro futures, 166 trades 2022-12..2026-11) on liquid sector / asset ETFs
# with tight weekly options: XLF, XLE, XLK, SMH, XLV, TLT (GLD/SLV failed in edge_rsi2_metals.py and stay out).
# Pre-registered with the head of desk 2026-12-20 (approved 06:54 UTC); this header and bar committed before
# any run. Mechanism claim being tested: short-term mean reversion in broad baskets is general, not
# index-specific (TLT is the out-of-asset test).
# Signal (verbatim from v2; rsi() and the adjusted-close handling are copied from qc/edge_rsi2_options.py, which
#   reproduced the futures run's 166 signals): at 15:45, ETF above its 200-day SMA and RSI(2) with today's price
#   as the close < 10 -> enter; exit at 15:45 when price > SMA5 (today included) or after 10 sessions.
#   One position per ETF.
# Vehicle here: the ETF itself, 1 unit per signal; return = raw exit / raw entry - 1 - 10 bps (stock-leg cost).
#   Dividends ignored (conservative). The V2 put credit spread runs ONLY if this passes (separate file).
# BAR (pre-registered), ETFs pooled: n >= 60, mean > 0, t_wk >= 2 (clustered by entry week), both halves positive
#   (entries 2022-12..2024-11 / 2024-12..2026-11). Reported, not gated: per ETF, P2 (entries 2025-07..),
#   worst trade, max DD in units (1 unit per trade, summed in entry order).
# Context (not gated): TIMING EDGE = trade return - (the ETF's mean daily close-to-close return over the window
#   x the trade's hold in sessions), the futures verdict's "dip timing vs drift" check.
# Window 2022-12-01..2026-11-30 (the futures run's). Runtime statistics only (QC log cap).
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import math, statistics
import numpy as np

ETFS = ["XLF", "XLE", "XLK", "SMH", "XLV", "TLT"]
RSI_IN, TREND, EXIT_SMA, MAX_HOLD = 10, 200, 5, 10   # v2, unchanged
COST = 0.0010
H1_END = date(2024, 11, 30)
P2_START = date(2025, 7, 1)


def rsi(x, n):
    d = np.diff(x[-60:])
    up, dn = np.clip(d, 0, None), np.clip(-d, 0, None)
    au, ad = up[:n].mean(), dn[:n].mean()
    for u, w in zip(up[n:], dn[n:]):
        au, ad = (au * (n - 1) + u) / n, (ad * (n - 1) + w) / n
    return 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)




class EdgeRsi2Sectors(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 12, 1)
        self.set_end_date(2026, 11, 30)
        self.set_cash(1_000_000)
        self.eq = {e: self.add_equity(e, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
                   for e in ETFS}
        self.held, self.rows, self.cnt = {}, [], {}
        self.daily = {e: [] for e in ETFS}   # raw 15:45 prices, one per session, for the drift benchmark
        spy = self.eq["XLF"]
        self.schedule.on(self.date_rules.every_day(spy), self.time_rules.before_market_close(spy, 15), self.decide)

    def _n(self, k, by=1):
        self.cnt[k] = self.cnt.get(k, 0) + by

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


    def decide(self):
        for e in ETFS:
            px = self.securities[self.eq[e]].price
            if px > 0:
                self.daily[e].append(px)
            c = self._closes(e)
            if c is None:
                continue
            if e in self.held:
                p = self.held[e]
                p["age"] += 1
                if c[-1] > c[-EXIT_SMA:].mean() or p["age"] >= MAX_HOLD:
                    self.rows.append({"etf": e, "d": p["d0"], "ret": px / p["px0"] - 1 - COST, "hold": p["age"]})
                    del self.held[e]
                continue
            if c[-1] > c[-TREND:].mean() and rsi(c, 2) < RSI_IN:
                self._n("Signals")
                self._n(f"{e}.Signals")
                self.held[e] = {"d0": self.time.date(), "px0": px, "age": 0}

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
        for e, p in list(self.held.items()):
            self._n("OpenAtEnd")
            self.rows.append({"etf": e, "d": p["d0"], "ret": self.securities[self.eq[e]].price / p["px0"] - 1 - COST,
                              "hold": p["age"]})
        rows = sorted(self.rows, key=lambda r: r["d"])
        drift = {}
        for e, px in self.daily.items():
            if len(px) > 1:
                drift[e] = (px[-1] / px[0]) ** (1.0 / (len(px) - 1)) - 1   # mean daily compounded return
        c = self._cell([(r["d"], r["ret"]) for r in rows])
        self._put("R1.pooled", c)
        ok = c.get("n", 0) >= 60 and c["mean"] > 0 and c["t"] >= 2 and c["h1"] > 0 and c["h2"] > 0
        self.set_runtime_statistic("BAR", "PASS" if ok else "FAIL")
        self._put("R1.timing_edge", self._cell([(r["d"], r["ret"] - drift.get(r["etf"], 0.0) * r["hold"]) for r in rows]))
        for e in ETFS:
            self._put(f"R1.{e}", self._cell([(r["d"], r["ret"]) for r in rows if r["etf"] == e]))
        self.set_runtime_statistic("drift_daily", " ".join(f"{e}={v*100:+.3f}%" for e, v in drift.items()))
        self.set_runtime_statistic("counts", ",".join(f"{k}={v}" for k, v in sorted(self.cnt.items())))
