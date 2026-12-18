# QuantConnect (LEAN) backtest: turn-of-the-month effect on SPY (Ariel 1987; Lakonishok-Smidt
# 1988; McConnell-Xu 2008: most of the equity premium arrives from the last trading day of a
# month through the third trading day of the next). Buy SPY at 15:45 two sessions before month
# end, sell at 15:45 on the third session of the new month. Otherwise cash.
# Pre-registered bar (2026-12-18, before the run): Sharpe >= 0.8 over 2022-12 to 2026-11, each half
# (2023-2024, 2025-2026) positive, max drawdown <= 25%, and 2024-2026 net positive.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *

SLIP = 0.0002  # 2 bps a side on SPY


class EdgeTom(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 12, 1)  # Noah 2026-12-18: last 4 years only, today's market
        self.set_end_date(2026, 11, 30)
        self.set_cash(100_000)
        sec = self.add_equity("SPY", Resolution.MINUTE)
        sec.set_slippage_model(ConstantSlippageModel(SLIP))
        self.spy = sec.symbol
        at = self.time_rules.before_market_close(self.spy, 15)
        # month_end(1) = one session before the last: a 15:45 buy holds through the last day's close
        self.schedule.on(self.date_rules.month_end(self.spy, 1), at, lambda: self.set_holdings(self.spy, 1.0))
        self.schedule.on(self.date_rules.month_start(self.spy, 2), at, lambda: self.liquidate(self.spy))
        self.schedule.on(self.date_rules.every_day(self.spy), at, self._year_mark)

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

