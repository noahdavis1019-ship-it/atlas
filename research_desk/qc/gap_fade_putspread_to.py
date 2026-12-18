# QuantConnect (LEAN) backtest: the turnover gap-up fade (B-dopen-d5.F.1.TO) as a PUT DEBIT SPREAD.
# Node (approved to validation 2026-12-18): gap-up >= 3% in a name whose 20-day dollar volume is
# >= 2.285% of its market cap. Discovery +202.0 bps hedged; QC liquid set +201.7, and UNHEDGED
# +129.7 bps over 5 days: the first fade cut with a real absolute move, so the fair options test
# (F.1's put spread lost because F.1's unhedged move was ~0).
# Vehicle (pre-registered with the head of desk, 2026-12-18): at 09:45 buy the ATM put (first strike
# at or below spot) and sell the put ~5% below, same expiry, nearest with 7-16 calendar days left;
# one combo order; skip a leg quoted wider than 15% of mid. Debit = 1% of equity per name, at most
# 20 names. Exit: combo close at 15:45 on the 5th session (the node's d5).
# PRE-REGISTERED BAR (2026-12-18, before any run), 2022-12-01..2026-11-30, $100k, ALL of:
#   CAGR >= 10%; max DD <= 25%; each half (2023-24, 2025-26) positive by Y####; mean P&L per
#   spread > 0 after fees; mechanics clean: StrayStockDays = 0, OneLeg <= 1% of entries,
#   Invalid <= 1% of orders. Any miss: options on the gap fade stay closed.
# Stated prior (swing desk, before the run): about break-even. Expected gain ~0.35 delta x 1.3% move
# ~= 0.45% of spot against ~0.3-0.5% of spot of theta, IV crush and bid-ask over 5 days.
# Diagnostic (not part of the bar, head of desk): for EVERY signal, traded or skipped, the stock's
# own short-side move from 09:45 on the signal day to 15:45 on day 5 (SignalN, SignalMovePct,
# TradedN). If SignalMovePct is near 0 instead of ~+1.3%, QC did not reproduce TO and the options
# result says nothing; a bar miss counts only if the signal reproduced.
# Mechanics from the call-credit audit (e104df6): combo fill-or-nothing, a one-leg fill flattened
# the same day, assignment flattened at once, invalid orders logged and counted.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *

GAP_MIN = 0.03        # desk GAP_MIN
PRICE_MIN = 10.0      # names under $10 rarely have tradable weeklies
ADV_MIN = 100e6       # QC liquid set, as gap_fade_pair_moo
ADV_DAYS = 20
TURNOVER_MIN = 0.02285  # B-dopen-d5.F.1.TO: 20-day dollar volume / market cap (top tercile cut)
HOLD_DAYS = 5         # node hold d5
DTE_MIN, DTE_MAX = 7, 16  # "1-2 week" expiry (head of desk)
WIDTH = 0.05          # short put ~5% below the long (ATM) put
RISK_PCT = 0.01       # debit (= max loss) per name = 1% of the account
MAX_NAMES = 20
MAX_SPREAD = 0.15     # skip a leg whose bid-ask is over 15% of mid


class GapFadePutSpreadTO(QCAlgorithm):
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
        self.signals = []      # (gap, underlying, prev close, signal price) from 09:28
        self.pending = {}      # underlying -> (long put, short put)
        self.open_pos = {}     # underlying -> (exit day index, [long, short])
        self.diag = {}         # underlying -> (start price at 09:45 or None, exit day index)
        self.diag_moves = []
        self.day_i = 0
        self.drop_after = []
        self.n = {"SignalN": 0, "TradedN": 0, "Entries": 0, "OneLeg": 0, "Assigned": 0,
                  "StrayStockDays": 0, "Invalid": 0, "Orders": 0, "NoChain": 0, "WideQuote": 0}
        t = self.time_rules
        self.schedule.on(self.date_rules.every_day(self.spy), t.before_market_open(self.spy, 2), self.signal)
        self.schedule.on(self.date_rules.every_day(self.spy), t.after_market_open(self.spy, 1), self.choose)
        self.schedule.on(self.date_rules.every_day(self.spy), t.after_market_open(self.spy, 15), self.buy)
        self.schedule.on(self.date_rules.every_day(self.spy), t.before_market_close(self.spy, 15), self.exit)

    def coarse(self, fundamental):
        self.prev_close = {}
        picks = []
        for c in fundamental:
            if not c.has_fundamental_data:
                continue
            h = self.dv.setdefault(c.symbol, [])
            h.append(c.dollar_volume)
            del h[:-ADV_DAYS]
            if len(h) < ADV_DAYS or c.price < PRICE_MIN:
                continue
            adv = sum(h) / ADV_DAYS
            mcap = getattr(c, "market_cap", 0) or 0
            if adv >= ADV_MIN and mcap > 0 and adv / mcap >= TURNOVER_MIN:
                self.prev_close[c.symbol] = c.price
                picks.append(c.symbol)
        # keep held names and diagnostic names subscribed until their day-5 mark
        return picks + list(self.open_pos) + [s for s in self.diag if s not in self.open_pos]

    def signal(self):
        self.day_i += 1
        self._year_mark()
        self.signals = []
        if self.time.date() < date(2022, 12, 1):
            return
        for sym, pc in self.prev_close.items():
            if sym in self.open_pos or sym in self.diag or not self.securities.contains_key(sym):
                continue
            p = self.securities[sym].price
            if p and pc and p / pc - 1 >= GAP_MIN:
                self.signals.append((p / pc - 1, sym, pc, p))
        self.signals.sort(reverse=True)
        for _, sym, _, _ in self.signals:  # every signal enters the diagnostic, traded or not
            self.diag[sym] = (None, self.day_i + HOLD_DAYS)
            self.n["SignalN"] += 1

    def choose(self):
        room = MAX_NAMES - len(self.open_pos)
        self.pending = {}
        for _, sym, pc, sig in self.signals:
            if len(self.pending) >= room:
                break
            spot = self.securities[sym].price
            if not self.securities[sym].is_tradable or self.securities[sym].is_delisted or spot <= 0:
                continue
            chain = self.option_chain_provider.get_option_contract_list(sym, self.time)
            puts = [c for c in chain if c.id.option_right == OptionRight.PUT
                    and DTE_MIN <= (c.id.date.date() - self.time.date()).days <= DTE_MAX]
            if not puts:
                self.n["NoChain"] += 1
                continue
            exp = min(c.id.date for c in puts)
            same = [c for c in puts if c.id.date == exp]
            at_or_below = [c for c in same if c.id.strike_price <= spot]
            if not at_or_below:
                self.n["NoChain"] += 1
                continue
            long_p = max(at_or_below, key=lambda c: c.id.strike_price)
            lower = [c for c in same if c.id.strike_price < long_p.id.strike_price]
            if not lower:
                self.n["NoChain"] += 1
                continue
            short_p = min(lower, key=lambda c: abs(c.id.strike_price - long_p.id.strike_price * (1 - WIDTH)))
            try:
                for c in (long_p, short_p):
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
        # diagnostic start prices for every signal of today, traded or not
        for sym, (start, exit_i) in list(self.diag.items()):
            if start is None and self.securities.contains_key(sym):
                px = self.securities[sym].price
                self.diag[sym] = (px if px > 0 else None, exit_i)
        budget = self.portfolio.total_portfolio_value * RISK_PCT
        for sym, (lp, sp) in self.pending.items():
            legs = [lp, sp]
            if not (self._quote_ok(lp) and self._quote_ok(sp)):
                self.n["WideQuote"] += 1
                self._drop(legs)
                continue
            debit = self.securities[lp].ask_price - self.securities[sp].bid_price
            width = lp.id.strike_price - sp.id.strike_price
            q = int(budget / (debit * 100)) if 0 < debit < width else 0
            if q < 1:
                self._drop(legs)
                continue
            self.combo_market_order([Leg.create(lp, 1), Leg.create(sp, -1)], q,
                                    tag=f"bear put {sym.value} debit={debit:.2f} width={width:.2f}")
            self.n["Entries"] += 1
            self.n["TradedN"] += 1
            self.open_pos[sym] = (self.day_i + HOLD_DAYS, legs)
        self.pending = {}

    def _drop(self, legs):
        for c in legs:
            if not self.portfolio[c].invested:
                self.remove_option_contract(c)

    def on_order_event(self, e):
        if e.status == OrderStatus.SUBMITTED:
            self.n["Orders"] += 1
        if e.status == OrderStatus.INVALID:
            self.n["Invalid"] += 1
            self.debug(f"invalid order {e.symbol.value}: {e.message}")
        if e.is_assignment:
            # a short put assigned delivers LONG stock: flatten the name at once
            self.n["Assigned"] += 1
            und = e.symbol.underlying
            for sym, (_, legs) in list(self.open_pos.items()):
                if sym == und:
                    for c in legs:
                        self.liquidate(c, tag="assigned: flatten other leg")
                    self.drop_after.append(legs)
                    del self.open_pos[sym]
            self.liquidate(und, tag="assigned: flatten stock")

    def _flat(self, sym, legs):
        for c in legs:
            self.liquidate(c, tag="exit d5")
        if self.portfolio[sym].invested:
            self.n["StrayStockDays"] += 1
            self.liquidate(sym, tag="exit: stray stock")

    def exit(self):
        for legs in self.drop_after:
            self._drop(legs)
        self.drop_after = []
        for sym, (exit_i, legs) in list(self.open_pos.items()):
            held = [self.portfolio[c].invested for c in legs]
            if any(held) and not all(held):  # a one-leg position (should not happen with combos)
                self.n["OneLeg"] += 1
                self._flat(sym, legs)
                self.drop_after.append(legs)
                del self.open_pos[sym]
        for sym, (exit_i, legs) in list(self.open_pos.items()):
            if self.day_i >= exit_i:
                self._flat(sym, legs)
                self.drop_after.append(legs)
                del self.open_pos[sym]
        # stock held outside any open spread is stray (assignment not flattened, etc.)
        held_und = set(self.open_pos)
        for kv in self.portfolio:
            s = kv.value
            if s.invested and s.symbol.security_type == SecurityType.EQUITY and s.symbol not in held_und:
                self.n["StrayStockDays"] += 1
                self.liquidate(s.symbol, tag="stray stock")
        # diagnostic: short-side move 09:45 -> day-5 15:45 for every signal
        for sym, (start, exit_i) in list(self.diag.items()):
            if self.day_i >= exit_i:
                px = self.securities[sym].price if self.securities.contains_key(sym) else 0
                if start and px > 0:
                    self.diag_moves.append(-(px / start - 1))
                del self.diag[sym]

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
        for k, val in self.n.items():
            self.set_runtime_statistic(k, str(val))
        m = sum(self.diag_moves) / len(self.diag_moves) if self.diag_moves else float("nan")
        self.set_runtime_statistic("SignalMovePct", f"{m * 100:+.2f}% (n={len(self.diag_moves)})")
