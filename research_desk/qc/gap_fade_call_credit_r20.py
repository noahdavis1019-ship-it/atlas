# QuantConnect (LEAN) backtest: the gap fade as a BEAR CALL CREDIT SPREAD (sell premium), R20 names only:
# gap-ups after a >=7% 20-day run-up (holdout_pass: +96 bps hedged, +56 unhedged).
# Why (2026-12-18): the put-spread version lost 95% by Nov 2025 (gap_fade_put_spread.json): the
# unhedged fade is ~0 bps for all gap-ups, and buying options paid ~11% of premium a trade in
# spread, theta and IV. After a gap-up, implied vol is high; selling a call spread collects that
# premium and theta, and wins if the stock fades OR just stops rising. Sell the first call strike
# at or above spot, buy the call WING above it, 14-45 DTE, exit at the 5th close.
# Size: max loss (width - credit) = RISK_PCT of the account per name. Long leg ordered first so
# LEAN margins the pair as a spread.
# Pre-registered bar (2026-12-18, before the run): over 2022-12 to 2026-11, Sharpe >= 0.5,
# CAGR > 0, each half (2023-2024, 2025-2026) positive by the Y#### runtime statistics, and
# max drawdown <= 30%.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *

GAP_MIN = 0.03        # desk GAP_MIN, the node's condition
PRICE_MIN = 10.0      # names under $10 rarely have liquid weekly/monthly puts
ADV_MIN = 100e6       # liquid half, as gap_fade_pair_moo: these names have tight option markets
ADV_DAYS = 20
HOLD_DAYS = 5         # node hold d5
DTE_MIN, DTE_MAX = 14, 45  # at least 2 weeks so a 5-day hold doesn't ride the last-week decay
WING = 0.05          # long call 5% above the short strike: caps a squeeze at ~5% of spot per share
RISK_PCT = 0.01       # max loss per name = 1% of the account
MAX_NAMES = 20        # at most 20% of the account at risk at once
RUNUP_MIN = 0.07     # B-dopen-d5.F.1.R20 (holdout_pass 2026-12-18): prior 20-session return >= 7%
MAX_SPREAD = 0.15     # skip a call whose bid-ask is over 15% of mid: the fill would eat the credit


class GapFadeCallCreditR20(QCAlgorithm):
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
            calls = [c for c in chain if c.id.option_right == OptionRight.CALL
                     and DTE_MIN <= (c.id.date.date() - self.time.date()).days <= DTE_MAX]
            if not calls or spot <= 0:
                continue
            exp = min(c.id.date for c in calls)
            same = [c for c in calls if c.id.date == exp]
            above = [c for c in same if c.id.strike_price >= spot]
            if not above:
                continue
            short_c = min(above, key=lambda c: c.id.strike_price)
            wing = [c for c in same if c.id.strike_price > short_c.id.strike_price]
            if not wing:
                continue
            long_c = min(wing, key=lambda c: abs(c.id.strike_price - short_c.id.strike_price * (1 + WING)))
            long_p, short_p = long_c, short_c  # pending holds (long leg, short leg)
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
        budget = self.portfolio.total_portfolio_value * RISK_PCT
        for sym, (lc, sc) in self.pending.items():
            legs = [lc, sc]
            if not (self._quote_ok(lc) and self._quote_ok(sc)):
                self._drop(legs)
                continue
            credit = self.securities[sc].bid_price - self.securities[lc].ask_price
            width = lc.id.strike_price - sc.id.strike_price
            risk = (width - credit) * 100
            q = int(budget / risk) if credit > 0 and risk > 0 else 0
            if q < 1:
                self._drop(legs)
                continue
            # one combo order: both legs fill or neither (audit e104df6: single-leg orders left
            # 32 naked long and 4 naked short calls)
            self.combo_market_order([Leg.create(lc, 1), Leg.create(sc, -1)], q,
                                    tag=f"bear call {sym.value} credit={credit:.2f}")
            self.open_pos[sym] = (self.day_i + HOLD_DAYS, legs)
        self.pending = {}

    def _drop(self, legs):
        for c in legs:
            if not self.portfolio[c].invested:
                self.remove_option_contract(c)

    def on_order_event(self, e):
        if e.status == OrderStatus.INVALID:
            self.debug(f"invalid order {e.symbol.value}: {e.message}")
        if e.is_assignment:
            # early assignment delivers short stock: flatten that name at once (audit: 47
            # assignments left -26,957 shares short that exit() never closed)
            und = e.symbol.underlying
            for sym, (_, legs) in list(self.open_pos.items()):
                if sym == und:
                    for c in legs:
                        self.liquidate(c, tag="assigned: flatten wing")
                    del self.open_pos[sym]
            self.liquidate(und, tag="assigned: cover stock")

    def _flat(self, sym, legs):
        for c in legs:
            self.liquidate(c, tag="exit d5")
        if self.portfolio[sym].invested:
            self.liquidate(sym, tag="exit: stray stock")

    def exit(self):
        for legs in self.drop_after:
            self._drop(legs)
        self.drop_after = []
        # a combo that filled one leg only (should not happen) is flattened the same day
        for sym, (exit_i, legs) in list(self.open_pos.items()):
            held = [self.portfolio[c].invested for c in legs]
            if any(held) and not all(held):
                self._flat(sym, legs)
                self.drop_after.append(legs)
                del self.open_pos[sym]
        for sym, (exit_i, legs) in list(self.open_pos.items()):
            if self.day_i >= exit_i:
                self._flat(sym, legs)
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
