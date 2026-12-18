# QuantConnect (LEAN) benchmark for edge_rsi2_futures: equal-weight SPY/QQQ/IWM/DIA held at a
# constant 0.42x the account (0.105x each), rebalanced on the first trading day of each month.
# Pre-registered comparison (head of desk, 2026-12-18, before any numbers): the RSI(2) futures book
# (CAGR 14.0%, max DD 12.0%) counts as an edge only if it beats this benchmark on CAGR / max DD AND
# on CAGR at matched max DD; otherwise it is reported as "leveraged dip-weighted index exposure".
# 0.42 = the strategy's average exposure (mean hold 3.53 sessions x 0.75 per signal, swing desk
# grade 95c4257). ETFs, not futures: no roll noise; QC pays no cash interest on either side.
# Matched DD in one run: besides the traded 0.42x book, the algorithm keeps VIRTUAL books at other
# exposures (same monthly-rebalanced weights, marked at each day's close) and reports each one's
# CAGR and max DD as runtime statistics, so the scale at which the benchmark's DD equals 12% can be
# read without another backtest.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import numpy as np

ETFS = ["SPY", "QQQ", "IWM", "DIA"]
EXPOSURE = 0.42                      # traded book
VIRTUAL = (0.42, 0.50, 0.55, 0.60, 0.65, 0.70, 0.80, 1.00)  # virtual books for matched DD


class BenchIndexExposure(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 12, 1)
        self.set_end_date(2026, 11, 30)
        self.set_cash(100_000)
        self.syms = [self.add_equity(t, Resolution.DAILY).symbol for t in ETFS]
        # virtual books: equity, shares per ETF, peak, max drawdown
        self.vb = {L: {"eq": 1.0, "sh": None, "peak": 1.0, "dd": 0.0} for L in VIRTUAL}
        self.last_px = None
        self.month = None
        self.days = 0
        self.schedule.on(self.date_rules.month_start(self.syms[0]), self.time_rules.after_market_open(self.syms[0], 30),
                         self.rebalance)

    def rebalance(self):
        for s in self.syms:
            self.set_holdings(s, EXPOSURE / len(self.syms))

    def on_data(self, data):
        # Daily bars: mark the virtual books at each close, rebalance them at a new month.
        if not all(data.bars.contains_key(s) for s in self.syms):
            return
        px = np.array([data.bars[s].close for s in self.syms])
        self._year_mark()
        new_month = self.month is not None and self.time.month != self.month
        for L, b in self.vb.items():
            if b["sh"] is not None:
                b["eq"] += float(np.dot(b["sh"], px - self.last_px))
                b["peak"] = max(b["peak"], b["eq"])
                b["dd"] = min(b["dd"], b["eq"] / b["peak"] - 1)
            if b["sh"] is None or new_month:
                b["sh"] = L * b["eq"] / len(px) / px
        self.last_px, self.month = px, self.time.month
        self.days += 1

    # Runtime statistics: one per calendar year, marked to market (same as the strategy).
    def _year_mark(self):
        y, v = self.time.year, self.portfolio.total_portfolio_value
        if getattr(self, "_y", None) is None:
            self._y, self._v0 = y, v
        elif y != self._y:
            self.set_runtime_statistic(f"Y{self._y}", f"{(v / self._v0 - 1) * 100:+.1f}%")
            self._y, self._v0 = y, v

    def on_end_of_algorithm(self):
        v = self.portfolio.total_portfolio_value
        self.set_runtime_statistic(f"Y{self._y}", f"{(v / self._v0 - 1) * 100:+.1f}%")
        yrs = max(self.days / 252.0, 1e-9)
        for L, b in self.vb.items():
            cagr = b["eq"] ** (1 / yrs) - 1
            self.set_runtime_statistic(f"V{L:.2f}", f"CAGR {cagr * 100:+.2f}% DD {b['dd'] * 100:.2f}%")
