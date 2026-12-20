# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: O3, bear-trend overbought fade, the RSI(2) MIRROR.
# Pre-registered with the head of desk 2026-12-20 (approved 06:54 UTC; power count first); this header and bar
# committed before any run. The symmetric test of the one rule that passed (edge_rsi2_futures v2).
# Mechanism claim: rallies inside downtrends are short covering and revert.
# Signal (v2 mirrored; rsi() and the adjusted-close handling copied unchanged): at 15:45, ETF BELOW its 200-day
#   SMA and RSI(2) with today's price as the close > 90 -> SHORT; cover at 15:45 when price < SMA5 (today
#   included) or after 10 sessions. One position per ETF. ETFs SPY/QQQ/IWM/DIA (stand-ins for MES/MNQ/M2K/MYM).
# Return per trade = -(raw exit / raw entry - 1) - 10 bps.
# POWER FIRST: little time was spent below SMA200 in 2022-12..2026-11 (mostly 2025-03..05; parts of 2023 for
#   IWM). BAR (pre-registered): n >= 30, else "UNDERPOWERED" (no verdict); otherwise pooled mean > 0,
#   t_wk >= 2, both halves positive (2022-12..2024-11 / 2024-12..2026-11). Context: per ETF, timing edge vs drift
#   (for a short: trade return + the ETF's mean daily return x hold).
# Window 2022-12-01..2026-11-30. Runtime statistics only. Research only: runs on QuantConnect, never on Atlas.
from AlgorithmImports import *
import math, statistics
import numpy as np

ETFS = ["SPY", "QQQ", "IWM", "DIA"]
RSI_OUT, TREND, EXIT_SMA, MAX_HOLD = 90, 200, 5, 10  # v2 mirrored: RSI(2) > 90, below SMA200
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




class Rsi2BearFade(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 12, 1)
        self.set_end_date(2026, 11, 30)
        self.set_cash(1_000_000)
        self.eq = {e: self.add_equity(e, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
                   for e in ETFS}
        self.held, self.rows, self.cnt = {}, [], {}
        self.daily = {e: [] for e in ETFS}   # raw 15:45 prices, one per session, for the drift benchmark
        spy = self.eq["SPY"]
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
                if c[-1] < c[-EXIT_SMA:].mean() or p["age"] >= MAX_HOLD:
                    self.rows.append({"etf": e, "d": p["d0"], "ret": -(px / p["px0"] - 1) - COST, "hold": p["age"]})
                    del self.held[e]
                continue
            if c[-1] < c[-TREND:].mean() and rsi(c, 2) > RSI_OUT:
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
            self.rows.append({"etf": e, "d": p["d0"], "ret": -(self.securities[self.eq[e]].price / p["px0"] - 1) - COST,
                              "hold": p["age"]})
        rows = sorted(self.rows, key=lambda r: r["d"])
        drift = {}
        for e, px in self.daily.items():
            if len(px) > 1:
                drift[e] = (px[-1] / px[0]) ** (1.0 / (len(px) - 1)) - 1   # mean daily compounded return
        self.set_runtime_statistic("POWER", f"signals={self.cnt.get('Signals', 0)} trades={len(rows)}")
        c = self._cell([(r["d"], r["ret"]) for r in rows])
        self._put("O3.pooled", c)
        if c.get("n", 0) < 30:
            verdict = "UNDERPOWERED"
        else:
            verdict = "PASS" if (c["mean"] > 0 and c["t"] >= 2 and c["h1"] > 0 and c["h2"] > 0) else "FAIL"
        self.set_runtime_statistic("BAR", verdict)
        self._put("O3.timing_edge", self._cell([(r["d"], r["ret"] + drift.get(r["etf"], 0.0) * r["hold"]) for r in rows]))
        for e in ETFS:
            self._put(f"O3.{e}", self._cell([(r["d"], r["ret"]) for r in rows if r["etf"] == e]))
        self.set_runtime_statistic("drift_daily", " ".join(f"{e}={v*100:+.3f}%" for e, v in drift.items()))
        self.set_runtime_statistic("counts", ",".join(f"{k}={v}" for k, v in sorted(self.cnt.items())))
