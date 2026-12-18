# QuantConnect (LEAN) backtest: RSI(2) dip-buy on liquid individual stocks (Connors-Alvarez,
# "Short Term Trading Strategies That Work", 2008). Noah trades stocks, so this is the
# stock version of edge_rsi2_dip.py. Each evening, among the TOP_N most traded stocks over $10
# that are above their 200-day average, rank those with RSI(2) < RSI_IN by lowest RSI and buy up
# to MAX_POS of them at the next open, 1/MAX_POS of the account each. Sell at the next open after
# a close above the 5-day average, or after MAX_HOLD sessions. Long only, no leverage.
# Pre-registered bar (2026-12-18, before the run): Sharpe >= 0.8 over 2022-12 to 2026-11, each half
# (2023-2024, 2025-2026) positive by the Y#### runtime statistics, max drawdown <= 25%, and
# 2024-2026 net positive.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *

TOP_N = 500       # most traded names: S&P-500-like liquidity, tight spreads
PRICE_MIN = 10.0  # under $10 the cent tick and fees are a bigger share of a 1-3% bounce
RSI_IN = 5        # published stock variant: RSI(2) < 5 (stocks are noisier than the index)
TREND = 200       # only dips in stocks above their 200-day average
EXIT_SMA = 5      # exit on a close above the 5-day average
MAX_POS = 10      # ten names at 10% each: spreads single-stock gap risk
MAX_HOLD = 10     # time stop
SLIP = 0.0005     # 5 bps a side: market-on-open in liquid large caps


class EdgeRsi2Stocks(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 12, 1)  # Noah 2026-12-18: last 4 years only, today's market
        self.set_end_date(2026, 11, 30)
        self.set_cash(100_000)
        self.universe_settings.resolution = Resolution.DAILY
        self.set_security_initializer(lambda s: s.set_slippage_model(ConstantSlippageModel(SLIP)))
        self.add_universe(self.coarse)
        self.ind = {}
        self.age = {}
        self.spy = self.add_equity("SPY", Resolution.DAILY).symbol
        self.schedule.on(self.date_rules.every_day(self.spy),
                         self.time_rules.after_market_open(self.spy, 1), self._year_mark)

    def coarse(self, coarse):
        picks = [c for c in coarse if c.has_fundamental_data and c.price > PRICE_MIN]
        picks.sort(key=lambda c: c.dollar_volume, reverse=True)
        keep = [c.symbol for c in picks[:TOP_N]]
        held = [s for s, h in self.portfolio.items() if h.invested]
        return list(set(keep) | set(held))

    def on_securities_changed(self, changes):
        for sec in changes.added_securities:
            s = sec.symbol
            if s == self.spy or s in self.ind:
                continue
            ind = (self.SMA(s, TREND, Resolution.DAILY), self.SMA(s, EXIT_SMA, Resolution.DAILY),
                   self.RSI(s, 2, MovingAverageType.WILDERS, Resolution.DAILY))
            for i in ind:
                self.warm_up_indicator(s, i, Resolution.DAILY)
            self.ind[s] = ind

    def on_data(self, data):
        # daily bars arrive after the close; orders placed here fill at the next open
        for s, h in list(self.portfolio.items()):
            if not h.invested or s not in self.ind:
                continue
            self.age[s] = self.age.get(s, 0) + 1
            _, sma5, _ = self.ind[s]
            px = self.securities[s].price
            if (sma5.is_ready and px > sma5.current.value) or self.age[s] >= MAX_HOLD:
                self.liquidate(s)
        held = sum(1 for s, h in self.portfolio.items() if h.invested and s in self.ind)
        room = MAX_POS - held
        if room <= 0:
            return
        cands = []
        for s, (sma200, sma5, rsi) in self.ind.items():
            if self.portfolio[s].invested or not (sma200.is_ready and rsi.is_ready):
                continue
            if s not in data.bars:
                continue
            px = data.bars[s].close
            if px > sma200.current.value and rsi.current.value < RSI_IN:
                cands.append((rsi.current.value, s))
        for _, s in sorted(cands)[:room]:
            self.set_holdings(s, 1.0 / MAX_POS)
            self.age[s] = 0

    # Runtime statistics: one per calendar year (Y2005 = +12.3%), marked to market.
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
