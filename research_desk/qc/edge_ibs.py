# QuantConnect (LEAN) backtest: internal bar strength mean reversion on SPY and QQQ (Pagonidis
# 2013; Alvarez). IBS = (price - day low) / (day high - day low) at 15:45. Buy when IBS < IBS_IN
# and price is above the 200-day average; sell at 15:45 the next session whose IBS > IBS_OUT,
# or after MAX_HOLD sessions. Long only, half the account per ETF.
# Pre-registered bar (2026-12-18, before the run): Sharpe >= 0.8 over 2022-12 to 2026-11, each half
# (2023-2024, 2025-2026) positive, max drawdown <= 25%, and 2024-2026 net positive.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import numpy as np

SYMS = ["SPY", "QQQ"]
IBS_IN = 0.2    # published: close in the bottom fifth of the day's range
IBS_OUT = 0.6   # exit once a session closes in the upper part of its range
TREND = 200     # bull-regime filter, as with the RSI(2) rule
MAX_HOLD = 5    # time stop
SLIP = 0.0002   # 2 bps a side


class EdgeIbs(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 12, 1)  # Noah 2026-12-18: last 4 years only, today's market
        self.set_end_date(2026, 11, 30)
        self.set_cash(100_000)
        self.syms = []
        for s in SYMS:
            sec = self.add_equity(s, Resolution.MINUTE)
            sec.set_slippage_model(ConstantSlippageModel(SLIP))
            self.syms.append(sec.symbol)
        self.closes = {s: [] for s in self.syms}
        hist = self.history(self.syms, 260, Resolution.DAILY)
        for s in self.syms:
            if s in hist.index.get_level_values(0):
                self.closes[s] = list(hist.loc[s]["close"].values)
            self.consolidate(s, Resolution.DAILY, self.on_day)
        self.hi, self.lo, self.age = {}, {}, {}
        self.schedule.on(self.date_rules.every_day(self.syms[0]),
                         self.time_rules.before_market_close(self.syms[0], 15), self.decide)

    def on_day(self, bar):
        h = self.closes[bar.symbol]
        h.append(bar.close)
        del h[:-260]
        self.hi.pop(bar.symbol, None)
        self.lo.pop(bar.symbol, None)

    def on_data(self, data):
        for s in self.syms:
            b = data.bars.get(s)
            if b is not None and self.time.hour * 60 + self.time.minute > 9 * 60 + 30:
                self.hi[s] = max(self.hi.get(s, b.high), b.high)
                self.lo[s] = min(self.lo.get(s, b.low), b.low)

    def decide(self):
        self._year_mark()
        for s in self.syms:
            px, hi, lo = self.securities[s].price, self.hi.get(s), self.lo.get(s)
            c = self.closes[s]
            if hi is None or hi <= lo or len(c) < TREND:
                continue
            ibs = (px - lo) / (hi - lo)
            if self.portfolio[s].invested:
                self.age[s] = self.age.get(s, 0) + 1
                if ibs > IBS_OUT or self.age[s] >= MAX_HOLD:
                    self.liquidate(s)
            elif ibs < IBS_IN and px > np.mean(c[-TREND:]):
                self.set_holdings(s, 1.0 / len(self.syms))
                self.age[s] = 0

    # Runtime statistics: one per calendar year (Y2005 = +12.3%), so the result shows whether
    # the edge holds in both halves of the history and in the desk holdout years 2024-2026.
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

