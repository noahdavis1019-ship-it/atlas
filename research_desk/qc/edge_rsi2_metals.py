# QuantConnect (LEAN) backtest: the RSI(2) dip-buy on MICRO GOLD and MICRO SILVER futures.
# Swing desk proxy pre-screen (df0a9cd, discovery 2024-01..2025-06): metal above its 200-day with
# RSI(2) < 10, long at the close, d5: +137.5 bps net, t_day 3.09, n=50, 72% hit; ex-crash +110.0.
# Same rule, sizing and roll handling as edge_rsi2_futures.py (index version).
# Pre-registered bar (2026-12-18, before the run): CAGR >= 10%, max drawdown <= 20%, each half
# (2023-2024, 2025-2026) positive by the Y#### runtime statistics, and per-trade mean > 0 net.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import numpy as np

FUTS = [Futures.Metals.MICRO_GOLD, Futures.Metals.MICRO_SILVER]  # MGC, SIL
RSI_IN = 10       # Connors' entry, as edge_rsi2_dip
TREND = 200
EXIT_SMA = 5
MAX_HOLD = 10
NOTIONAL_PER_SIGNAL = 0.75  # same as the index run, for a like-for-like comparison; two markets,
                            # so at most 1.5x the account


def rsi(x, n):
    d = np.diff(x[-60:])
    up, dn = np.clip(d, 0, None), np.clip(-d, 0, None)
    au, ad = up[:n].mean(), dn[:n].mean()
    for u, w in zip(up[n:], dn[n:]):
        au, ad = (au * (n - 1) + u) / n, (ad * (n - 1) + w) / n
    return 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)


class EdgeRsi2Metals(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 12, 1)
        self.set_end_date(2026, 11, 30)
        self.set_cash(100_000)
        self.futs = []
        for f in FUTS:
            fut = self.add_future(f, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.BACKWARDS_RATIO,
                                  data_mapping_mode=DataMappingMode.OPEN_INTEREST, contract_depth_offset=0)
            self.futs.append(fut)
        self.closes = {f.symbol: [] for f in self.futs}
        for f in self.futs:
            h = self.history(f.symbol, 260, Resolution.DAILY)
            if len(h):
                self.closes[f.symbol] = list(h["close"].values)
            self.consolidate(f.symbol, Resolution.DAILY, self.on_day)
        self.held = {}  # canonical -> (contract symbol, age)
        self.schedule.on(self.date_rules.every_day("SPY"), self.time_rules.before_market_close("SPY", 15), self.decide)
        self.add_equity("SPY", Resolution.DAILY)  # calendar only

    def on_day(self, bar):
        h = self.closes[bar.symbol]
        h.append(bar.close)
        del h[:-260]

    def on_symbol_changed_events(self, events):
        # Roll an open position into the new front contract. SymbolChangedEvent.new_symbol is a
        # string, not a Symbol: the first run's market_order(ev.new_symbol, q) placed nothing, so 9
        # trades were closed at the roll and never reopened. The future's .mapped is the new Symbol.
        by_sym = {f.symbol: f for f in self.futs}
        for sym, ev in events.items():
            if sym in self.held and sym in by_sym:
                old, age = self.held[sym]
                q = self.portfolio[old].quantity
                new = by_sym[sym].mapped
                if q and new is not None and new != old:
                    self.liquidate(old, tag="roll out")
                    self.market_order(new, q, tag="roll in")
                    self.held[sym] = (new, age)
                elif not q:
                    del self.held[sym]

    def decide(self):
        self._year_mark()
        for f in self.futs:
            s = f.symbol
            px = self.securities[s].price
            c = np.array(self.closes[s] + [px])
            if len(c) < TREND + 1 or px <= 0 or f.mapped is None:
                continue
            if s in self.held:
                contract, age = self.held[s]
                age += 1
                if px > c[-EXIT_SMA:].mean() or age >= MAX_HOLD:
                    self.liquidate(contract, tag="exit")
                    del self.held[s]
                else:
                    self.held[s] = (contract, age)
            elif px > c[-TREND:].mean() and rsi(c, 2) < RSI_IN:
                m = self.securities[f.mapped]
                mult = m.symbol_properties.contract_multiplier
                mp = m.price or px
                q = int(self.portfolio.total_portfolio_value * NOTIONAL_PER_SIGNAL / (mp * mult))
                if q > 0:
                    self.market_order(f.mapped, q, tag=f"entry rsi2 {s.value}")
                    self.held[s] = (f.mapped, 0)

    # Runtime statistics: one per calendar year, marked to market.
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
