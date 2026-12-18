# QuantConnect (LEAN) backtest: time-series momentum across asset classes, long or cash
# (Moskowitz-Ooi-Pedersen 2012; Faber 2007). Month start: hold each ETF whose 12-month return
# is positive, sized to TARGET_VOL / its 60-day volatility, split evenly; else cash. Covers the
# futures-proxy list (stocks, bonds, gold, commodities). Long only, no leverage.
# Pre-registered bar (2026-12-18, before the run): Sharpe >= 0.8 over 2007-2026, each half
# positive, max drawdown <= 25%, and 2024-2026 net positive.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import numpy as np

SYMS = ["SPY", "QQQ", "IWM", "EFA", "EEM", "TLT", "IEF", "GLD", "DBC"]  # DBC starts 2006-02
LOOKBACK = 252     # 12-month return: the published signal
VOL_DAYS = 60      # volatility window for sizing
TARGET_VOL = 0.10  # per-asset vol target; gross is capped at 100% (no leverage)
SLIP = 0.0003      # 3 bps a side: all nine are penny-spread ETFs, traded once a month


class EdgeTsmom(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2007, 1, 1)
        self.set_end_date(2026, 11, 30)
        self.set_cash(100_000)
        self.syms = []
        for s in SYMS:
            sec = self.add_equity(s, Resolution.DAILY)
            sec.set_slippage_model(ConstantSlippageModel(SLIP))
            self.syms.append(sec.symbol)
        self.schedule.on(self.date_rules.month_start(self.syms[0]),
                         self.time_rules.after_market_open(self.syms[0], 30), self.rebalance)
        self.schedule.on(self.date_rules.every_day(self.syms[0]),
                         self.time_rules.after_market_open(self.syms[0], 31), self._year_mark)

    def rebalance(self):
        hist = self.history(self.syms, LOOKBACK + 1, Resolution.DAILY)
        w = {}
        for s in self.syms:
            if s not in hist.index.get_level_values(0):
                continue
            c = hist.loc[s]["close"].values
            if len(c) < LOOKBACK + 1:
                continue
            if c[-1] / c[0] - 1 > 0:
                vol = np.std(np.diff(np.log(c[-VOL_DAYS - 1:]))) * np.sqrt(252)
                w[s] = min(1.0, TARGET_VOL / max(vol, 1e-4)) / len(self.syms)
        gross = sum(w.values())
        if gross > 1:
            w = {s: x / gross for s, x in w.items()}
        for s in self.syms:
            if s not in w and self.portfolio[s].invested:
                self.liquidate(s)
        for s, x in w.items():
            self.set_holdings(s, x)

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

