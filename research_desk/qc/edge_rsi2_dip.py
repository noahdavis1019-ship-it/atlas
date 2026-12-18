# QuantConnect (LEAN) backtest: RSI(2) dip-buy in an uptrend on the index ETFs (Connors, 2008).
# Rule: at 15:45, if price is above its 200-day average and RSI(2) (with today's price as the
# close) is under RSI_IN, buy 1/N of the account. Sell at 15:45 when price closes above the
# 5-day average, or after MAX_HOLD sessions. Long only, no leverage, works in a cash account.
# Pre-registered bar (2026-12-18, before the run): Sharpe >= 0.8 over 2022-12 to 2026-11, each half
# (2023-2024, 2025-2026) positive, max drawdown <= 25%, and 2024-2026 net positive.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import numpy as np

SYMS = ["SPY", "QQQ", "IWM", "DIA"]  # the four index ETFs with history back to 2005
RSI_IN = 10       # Connors' published entry: RSI(2) < 10 (deep 1-2 day oversold)
TREND = 200       # only buy dips above the 200-day average (bull regime), as published
EXIT_SMA = 5      # exit on a close above the 5-day average, as published
MAX_HOLD = 10     # time stop: a dip that has not bounced in two weeks is a trend change
SLIP = 0.0002     # 2 bps a side: index ETFs trade at a 1-cent spread on $400+ prices


def rsi(x, n):
    d = np.diff(x[-60:])
    up, dn = np.clip(d, 0, None), np.clip(-d, 0, None)
    au, ad = up[:n].mean(), dn[:n].mean()
    for u, w in zip(up[n:], dn[n:]):  # Wilder smoothing
        au, ad = (au * (n - 1) + u) / n, (ad * (n - 1) + w) / n
    return 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)


class EdgeRsi2Dip(QCAlgorithm):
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
        self.age = {}
        self.schedule.on(self.date_rules.every_day(self.syms[0]),
                         self.time_rules.before_market_close(self.syms[0], 15), self.decide)

    def on_day(self, bar):
        h = self.closes[bar.symbol]
        h.append(bar.close)
        del h[:-260]

    def decide(self):
        self._year_mark()
        for s in self.syms:
            px = self.securities[s].price
            c = np.array(self.closes[s] + [px])
            if len(c) < TREND + 1 or px <= 0:
                continue
            if self.portfolio[s].invested:
                self.age[s] = self.age.get(s, 0) + 1
                if px > c[-EXIT_SMA:].mean() or self.age[s] >= MAX_HOLD:
                    self.liquidate(s)
            elif px > c[-TREND:].mean() and rsi(c, 2) < RSI_IN:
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

