# QuantConnect (LEAN) backtest: gap-up fade as a beta-hedged pair.
# Desk nodes B-dopen-d5.F.1 / B-dclose-d5.F.1 (holdout_pass 2026-12-15) and the non-gap
# control (2026-12-16): short a >=3% gap-up, long beta x SPY, exit at the 5th close.
# Liquid half first (swing lane cost section: GC borrow, ~35-50bps net expected).
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import numpy as np

GAP_MIN = 0.03          # desk GAP_MIN: Noah's starting point, every node is conditioned on it
PRICE_MIN = 5.0         # desk PRICE_MIN: unadjusted prior close (penny stocks excluded)
ADV_MIN = 100e6         # liquid half: the desk floor is $20M; ~median ADV of the gap-up set
ADV_DAYS = 20           # average dollar volume over 20 sessions, as the desk's liquidity floor
                        # (one day's volume let NPA in on the first run)
HOLD_DAYS = 5           # node hold d5
BETA_DAYS = 60          # beta window; clipped to [0, 3] as in market.beta_used
MAX_NAMES = 20          # concurrent shorts cap; equal gross per name
ENTRY = "open"          # "open" = B-dopen-d5.F.1 (first minute after the open), "close" = B-dclose-d5.F.1


class GapFadePair(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2023, 12, 1)  # 20 sessions to fill the ADV window before 2024
        self.set_end_date(2026, 11, 30)
        self.set_cash(100_000)
        self.settings.minimum_order_margin_portfolio_percentage = 0
        self.spy = self.add_equity("SPY", Resolution.MINUTE).symbol
        self.universe_settings.resolution = Resolution.MINUTE
        self.universe_settings.data_normalization_mode = DataNormalizationMode.RAW
        self.add_universe(self.coarse)
        self.prev_close = {}
        self.dv = {}         # symbol -> recent daily dollar volumes
        self.open_pos = {}   # symbol -> (exit date index, spy qty)
        self.day_i = 0
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.after_market_open(self.spy, 1), self.enter_open)
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.before_market_close(self.spy, 2), self.at_close)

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
                self.prev_close[c.symbol] = c.price  # raw prior close (coarse runs before the open)
                picks.append(c.symbol)
        return picks

    def beta(self, sym):
        h = self.history([sym, self.spy], BETA_DAYS + 1, Resolution.DAILY)
        try:
            c = h["close"].unstack(0).pct_change().dropna()
            b = c[sym].cov(c[self.spy]) / c[self.spy].var()
            return float(np.clip(b, 0, 3))
        except Exception:
            return 1.0

    def candidates(self, price_of):
        out = []
        for sym, pc in self.prev_close.items():
            if sym in self.open_pos or not self.securities.contains_key(sym):
                continue
            p = price_of(sym)
            if p and pc and p / pc - 1 >= GAP_MIN:
                out.append((sym, pc, p))
        return out

    def short_pair(self, syms):
        room = MAX_NAMES - len(self.open_pos)
        gross = self.portfolio.total_portfolio_value / (2 * MAX_NAMES)
        for sym, pc, sig in syms[:max(room, 0)]:
            px = self.securities[sym].price
            if px <= 0 or not self.securities[sym].is_tradable:
                continue
            q = -int(gross / px)
            if q == 0:
                continue
            b = self.beta(sym)
            sq = int(b * gross / self.securities[self.spy].price)
            tag = f"entry prev_c={pc:.4f} signal={sig:.4f} beta={b:.2f}"
            self.market_order(sym, q, tag=tag)
            if sq:
                self.market_order(self.spy, sq, tag=f"hedge {sym.value}")
            self.open_pos[sym] = (self.day_i + HOLD_DAYS, sq)

    def enter_open(self):
        self.day_i += 1
        if ENTRY == "open":
            # first minute's open stands in for the opening print
            self.short_pair(self.candidates(lambda s: self.securities[s].open))

    def at_close(self):
        for sym, (exit_i, sq) in list(self.open_pos.items()):
            if self.day_i >= exit_i:
                self.liquidate(sym, tag="exit")
                if sq:
                    self.market_order(self.spy, -sq, tag=f"unhedge {sym.value}")
                del self.open_pos[sym]
        if ENTRY == "close":
            self.short_pair(self.candidates(lambda s: self.securities[s].open))
