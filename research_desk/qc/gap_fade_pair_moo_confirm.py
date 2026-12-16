# QuantConnect (LEAN) backtest: gap-up fade as a beta-hedged pair, entered market-on-open,
# with an open confirmation. Variant of gap_fade_pair_moo.py (N=20) with ONE change: at 09:31,
# cover any pair entered today whose opening print is < GAP_MIN above the prior close.
# Why (swing lane, reports/qc/2026-12-16-gap_fade_pair_n40-orders_diag.py, QC orders on
# discovery dates only): ~41% of MOO entries had a premarket gap >= 3% but OPENED below 3%;
# those are not B-dopen-d5.F.1 events and their stock leg lost (-13.5 / -33.8 bps), while
# entries that opened >= 3% earned +85.4 / +52.4.
# Variant of gap_fade_pair.py (2026-12-16) with ONE change: the entry. QC's order list showed the
# 09:31 market order filling a median 33 bps below the first-minute open (the short sold after
# the first minute's drop). Here the signal is the premarket gap at 09:28 (last extended-hours
# price / raw prior close >= GAP_MIN) and both legs are market-on-open orders, filled at the
# opening print. Discovery (swing lane, reports/qc/2026-12-16-gap_fade_pair-tail_entry_diag.py):
# premarket gap >= 3% keeps 6,679 of 7,530 open-gap events at +86.8 net vs +83.3 for all.
# No stop, no gap cap: in discovery both lowered the mean (cap <15%: +72.9; stop 15%: +69.0),
# because the largest gaps earn the most (gap 15-25%: +337.9) and the stop covers before the fade.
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
# entry: market-on-open, signal from the 09:28 premarket price (B-dopen-d5.F.1 only)


class GapFadePairMOOConfirm(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2023, 12, 1)  # 20 sessions to fill the ADV window before 2024
        self.set_end_date(2026, 11, 30)
        self.set_cash(100_000)
        self.settings.minimum_order_margin_portfolio_percentage = 0
        self.spy = self.add_equity("SPY", Resolution.MINUTE).symbol
        self.universe_settings.resolution = Resolution.MINUTE
        self.universe_settings.data_normalization_mode = DataNormalizationMode.RAW
        self.universe_settings.extended_market_hours = True  # premarket prices for the 09:28 signal
        self.add_universe(self.coarse)
        self.prev_close = {}
        self.dv = {}         # symbol -> recent daily dollar volumes
        self.open_pos = {}   # symbol -> (exit date index, spy qty)
        self.day_i = 0
        self.today = {}      # symbol -> prior close, entered this morning
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.before_market_open(self.spy, 2), self.enter_premarket)
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.before_market_close(self.spy, 2), self.at_close)
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.after_market_open(self.spy, 1), self.confirm_open)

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
            self.market_on_open_order(sym, q, tag=tag)
            if sq:
                self.market_on_open_order(self.spy, sq, tag=f"hedge {sym.value}")
            self.open_pos[sym] = (self.day_i + HOLD_DAYS, sq)
            self.today[sym] = pc

    def enter_premarket(self):
        self.day_i += 1
        self.today = {}
        # last premarket trade stands in for the open; the fill is the opening print
        self.short_pair(self.candidates(lambda s: self.securities[s].price))

    def confirm_open(self):
        # the first regular-session minute's open stands in for the opening print
        for sym, pc in list(self.today.items()):
            op = self.securities[sym].open
            if sym in self.open_pos and op and op / pc - 1 < GAP_MIN:
                self.liquidate(sym, tag=f"unconfirmed open={op:.4f}")
                sq = self.open_pos.pop(sym)[1]
                if sq:
                    self.market_order(self.spy, -sq, tag=f"unhedge {sym.value}")
        self.today = {}

    def at_close(self):
        for sym, (exit_i, sq) in list(self.open_pos.items()):
            if self.day_i >= exit_i:
                self.liquidate(sym, tag="exit")
                if sq:
                    self.market_order(self.spy, -sq, tag=f"unhedge {sym.value}")
                del self.open_pos[sym]
