# R20 variant (2026-12-18): only gap-ups after a >=7% 20-day run-up (swing desk, discovery +185 bps).
# QuantConnect (LEAN) backtest: the desk's one surviving edge (fade a >=3% gap-up, exit at the
# 5th close; B-dopen-d5.F.1, holdout_pass) traded with PUTS instead of short shares.
# Noah, 2026-12-18: he trades options or futures, not shares. Single-stock futures no longer
# list in the US, so the stock-level fade goes through options. Puts also remove the borrow
# problem and cap the loss on a squeeze at the premium paid.
# Signal: 09:28 premarket price / raw prior close >= GAP_MIN (as gap_fade_pair_moo). The put is
# chosen at 09:31 and bought at 09:45: option quotes are widest in the first 15 minutes.
# SPREAD = False: one ATM put. SPREAD = True: put debit spread (buy ATM, sell SHORT_OTM below),
# which halves the premium and the volatility paid. Fills are at the ask / bid (QC quote fills).
# Pre-registered bar (2026-12-18, before the run): over 2022-12 to 2026-11, Sharpe >= 0.5,
# CAGR > 0, each half (2023-2024, 2025-2026) positive by the Y#### runtime statistics, and
# max drawdown <= 30% (options: larger swings than the hedged share pair).
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *

SPREAD = True
GAP_MIN = 0.03        # desk GAP_MIN, the node's condition
PRICE_MIN = 10.0      # names under $10 rarely have liquid weekly/monthly puts
ADV_MIN = 100e6       # liquid half, as gap_fade_pair_moo: these names have tight option markets
ADV_DAYS = 20
HOLD_DAYS = 5         # node hold d5
DTE_MIN, DTE_MAX = 14, 45  # at least 2 weeks so a 5-day hold doesn't ride the last-week decay
SHORT_OTM = 0.05      # spread short leg 5% below spot: the median 5-day fade is well inside this
PREMIUM_PCT = 0.01    # 1% of the account in premium per name: a loss is capped at 1%
MAX_NAMES = 20        # at most 20% of the account in premium at once
MAX_SPREAD = 0.15     # skip a put whose bid-ask is over 15% of mid: the fill would eat the edge
RUNUP_MIN = 0.07     # swing desk node B-dopen-d5.F.1.R20: prior 20-session return >= 7% (top tercile), +185 vs +104 bps


class GapFadePutSpreadR20(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 11, 1)  # ADV window fills in November; trading from December
        self.set_end_date(2026, 11, 30)
        self.set_cash(100_000)
        self.spy = self.add_equity("SPY", Resolution.MINUTE).symbol
        self.universe_settings.resolution = Resolution.MINUTE
        self.universe_settings.data_normalization_mode = DataNormalizationMode.RAW
        self.universe_settings.extended_market_hours = True
        self.add_universe(self.coarse)
        self.prev_close, self.dv = {}, {}
        self.signals = []     # (underlying, prev close, signal price) from 09:28
        self.pending = {}     # underlying -> (long put, short put or None)
        self.open_pos = {}    # underlying -> (exit day index, [option symbols])
        self.day_i = 0
        self.drop_after = []  # exited contracts, unsubscribed at the next exit check
        t = self.time_rules
        self.schedule.on(self.date_rules.every_day(self.spy), t.before_market_open(self.spy, 2), self.signal)
        self.schedule.on(self.date_rules.every_day(self.spy), t.after_market_open(self.spy, 1), self.choose)
        self.schedule.on(self.date_rules.every_day(self.spy), t.after_market_open(self.spy, 15), self.buy)
        self.schedule.on(self.date_rules.every_day(self.spy), t.before_market_close(self.spy, 15), self.exit)

    def coarse(self, coarse):
        self.prev_close = {}
        picks = []
        for c in coarse:
            if not c.has_fundamental_data:
                continue
            h = self.dv.setdefault(c.symbol, [])
            h.append(c.dollar_volume)
            del h[:-ADV_DAYS]
            if len(h) == ADV_DAYS and sum(h) / ADV_DAYS >= ADV_MIN and c.price >= PRICE_MIN:
                self.prev_close[c.symbol] = c.price
                picks.append(c.symbol)
        return picks + [s for s in self.open_pos]

    def signal(self):
        self.day_i += 1
        self._year_mark()
        self.signals = []
        if self.time.date() < date(2022, 12, 1):
            return
        for sym, pc in self.prev_close.items():
            if sym in self.open_pos or not self.securities.contains_key(sym):
                continue
            p = self.securities[sym].price
            if p and pc and p / pc - 1 >= GAP_MIN and self.runup(sym, pc) >= RUNUP_MIN:
                self.signals.append((p / pc - 1, sym, pc, p))
        self.signals.sort(reverse=True)  # biggest gaps first: they faded most in discovery

    def runup(self, sym, pc):
        """Return over the 20 sessions before the gap: prior close / close 20 sessions earlier."""
        h = self.history(sym, 21, Resolution.DAILY)
        try:
            c = h["close"].values
            return pc / c[0] - 1 if len(c) == 21 else -1.0
        except Exception:
            return -1.0

    def choose(self):
        room = MAX_NAMES - len(self.open_pos)
        self.pending = {}
        for _, sym, pc, sig in self.signals:
            if len(self.pending) >= room:
                break
            spot = self.securities[sym].price
            if not self.securities[sym].is_tradable or self.securities[sym].is_delisted:
                continue  # LNW 2025-11-13: a delisted underlying raised at add_option_contract
            chain = self.option_chain_provider.get_option_contract_list(sym, self.time)
            puts = [c for c in chain if c.id.option_right == OptionRight.PUT
                    and DTE_MIN <= (c.id.date.date() - self.time.date()).days <= DTE_MAX]
            if not puts or spot <= 0:
                continue
            exp = min(c.id.date for c in puts)
            same = [c for c in puts if c.id.date == exp]
            long_p = min(same, key=lambda c: abs(c.id.strike_price - spot))
            short_p = None
            if SPREAD:
                below = [c for c in same if c.id.strike_price < long_p.id.strike_price]
                if not below:
                    continue
                short_p = min(below, key=lambda c: abs(c.id.strike_price - spot * (1 - SHORT_OTM)))
            try:
                for c in (long_p, short_p):
                    if c is not None:
                        self.add_option_contract(c, Resolution.MINUTE)
            except Exception as e:  # one bad name must not end the backtest (rule 7)
                self.debug(f"skip {sym.value}: {e}")
                continue
            self.pending[sym] = (long_p, short_p)

    def _quote_ok(self, c):
        s = self.securities[c]
        mid = (s.bid_price + s.ask_price) / 2
        return s.bid_price > 0 and s.ask_price > 0 and (s.ask_price - s.bid_price) / mid <= MAX_SPREAD

    def buy(self):
        budget = self.portfolio.total_portfolio_value * PREMIUM_PCT
        for sym, (lp, sp) in self.pending.items():
            legs = [c for c in (lp, sp) if c is not None]
            if not self._quote_ok(lp) or (sp is not None and not self._quote_ok(sp)):
                self._drop(legs)  # unbought contracts stay subscribed otherwise and slow the run
                continue
            debit = self.securities[lp].ask_price - (self.securities[sp].bid_price if sp is not None else 0)
            q = int(budget / (debit * 100)) if debit > 0 else 0
            if q < 1:
                self._drop(legs)
                continue
            self.market_order(lp, q, tag=f"long put {sym.value} gap")
            legs = [lp]
            if sp is not None:
                self.market_order(sp, -q, tag=f"short put {sym.value}")
                legs.append(sp)
            self.open_pos[sym] = (self.day_i + HOLD_DAYS, legs)
        self.pending = {}

    def _drop(self, legs):
        for c in legs:
            if not self.portfolio[c].invested:
                self.remove_option_contract(c)

    def exit(self):
        for legs in self.drop_after:
            self._drop(legs)
        self.drop_after = []
        for sym, (exit_i, legs) in list(self.open_pos.items()):
            if self.day_i >= exit_i:
                for c in legs:
                    self.liquidate(c, tag="exit d5")
                self.drop_after.append(legs)  # unsubscribe next session, after the fills
                del self.open_pos[sym]

    # Runtime statistics: one per calendar year (Y2023 = +12.3%), marked to market.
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
