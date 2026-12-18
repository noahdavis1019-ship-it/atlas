# QuantConnect (LEAN) backtest: the RSI(2) dip-buy on MICRO GOLD and MICRO SILVER futures.
# Swing desk proxy pre-screen (df0a9cd, discovery 2024-01..2025-06): metal above its 200-day with
# RSI(2) < 10, long at the close, d5: +137.5 bps net, t_day 3.09, n=50, 72% hit; ex-crash +110.0.
# Second version (2026-12-18): the first run (-7.8%/yr) was a mechanics artifact per the swing
# desk audit (92dbc46): 16 of 52 trades sat in delivery-month contracts and carried 125% of the
# loss; the other 36 averaged +0.33%. Same fixes as edge_rsi2_futures.py: signal on GLD/SLV,
# contract chosen from the chain in an active month, rolled a week before the delivery month.
# Pre-registered bar: CAGR >= 10%, max drawdown <= 20%, each half positive.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
from datetime import timedelta, datetime
import numpy as np

# ETF that carries the signal -> micro future that carries the trade
PAIRS = [("GLD", Futures.Metals.MICRO_GOLD), ("SLV", Futures.Metals.MICRO_SILVER)]
# The months that trade, per market; serial months are thin (the audit's worst prints were there)
ACTIVE_MONTHS = {"GLD": {2, 4, 6, 8, 10, 12},  # gold G J M Q V Z
                 "SLV": {3, 5, 7, 9, 12}}      # silver H K N U Z
METAL = True          # physical delivery: deadline counts from the delivery month's first day
RSI_IN = 10       # Connors' entry, as edge_rsi2_dip
TREND = 200
EXIT_SMA = 5
MAX_HOLD = 10
NOTIONAL_PER_SIGNAL = 0.75  # unchanged from the first run; two markets, so at most 1.5x the account
ROLL_DAYS = 7      # roll a week before expiry (index) or before the delivery month starts (metals,
                   # whose first notice day is the last business day of the prior month); volume
                   # has moved to the next contract by then
ENTRY_BUFFER = 14  # a new entry can hold up to 10 sessions (~14 calendar days), so it never enters
                   # a contract that would need rolling during a normal hold


def rsi(x, n):
    d = np.diff(x[-60:])
    up, dn = np.clip(d, 0, None), np.clip(-d, 0, None)
    au, ad = up[:n].mean(), dn[:n].mean()
    for u, w in zip(up[n:], dn[n:]):
        au, ad = (au * (n - 1) + u) / n, (ad * (n - 1) + w) / n
    return 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)


def deadline(contract):
    e = contract.id.date
    if METAL:
        return datetime(e.year, e.month, 1) - timedelta(days=ROLL_DAYS)
    return e - timedelta(days=ROLL_DAYS)


class EdgeRsi2Metals(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 12, 1)
        self.set_end_date(2026, 11, 30)
        self.set_cash(100_000)
        self.pairs = []
        for etf, fut in PAIRS:
            e = self.add_equity(etf, Resolution.MINUTE).symbol
            f = self.add_future(fut, Resolution.MINUTE).symbol  # canonical, used for the chain only
            self.pairs.append((e, f))
        self.held = {}    # etf -> [contract, age]
        self.target = {}  # etf -> contract to use today (subscribed in the morning)
        self.rolls = self.roll_fails = 0
        self.no_target = 0   # signals skipped for want of a priced contract (else silent)
        self.same_day = 0    # days history already held today's bar (dropped so it is not counted twice)
        self.shown = {}      # etf -> contracts printed, to confirm the deadline arithmetic
        spy = self.pairs[0][0]
        self.schedule.on(self.date_rules.every_day(spy), self.time_rules.after_market_open(spy, 5), self.pick)
        self.schedule.on(self.date_rules.every_day(spy), self.time_rules.before_market_close(spy, 15), self.decide)

    def pick(self):
        # Choose and subscribe today's contract per market early, so it has prices by 15:45.
        for e, f in self.pairs:
            ok = [c for c in self.future_chain_provider.get_future_contract_list(f, self.time)
                  if deadline(c) - self.time > timedelta(days=ENTRY_BUFFER)
                  and (ACTIVE_MONTHS is None or c.id.date.month in ACTIVE_MONTHS[e.value])]
            if ok:
                c = min(ok, key=lambda s: s.id.date)
                old = self.target.get(e)
                if old is not None and old != c and not any(h[0] == old for h in self.held.values()):
                    self.remove_security(old)  # keep subscriptions to held + today's contracts
                self.add_future_contract(c, Resolution.MINUTE)
                self.target[e] = c
                if old != c and self.shown.get(e, 0) < 3:
                    self.shown[e] = self.shown.get(e, 0) + 1
                    self.debug(f"{e.value} -> {c.value} expiry {c.id.date:%Y-%m-%d} deadline {deadline(c):%Y-%m-%d}")

    def decide(self):
        self._year_mark()
        for e, f in self.pairs:
            px = self.securities[e].price
            hist = self.history(e, TREND + 5, Resolution.DAILY)
            if px <= 0 or len(hist) < TREND:
                continue
            if hist.index[-1][-1].date() == self.time.date():
                hist = hist.iloc[:-1]
                self.same_day += 1
            c = np.append(hist["close"].values, px)
            if e in self.held:
                contract, age = self.held[e]
                age += 1
                if px > c[-EXIT_SMA:].mean() or age >= MAX_HOLD:
                    self.liquidate(contract, tag="exit")
                    del self.held[e]
                    continue
                if self.time >= deadline(contract):
                    nxt = self.target.get(e)
                    q = self.portfolio[contract].quantity
                    self.liquidate(contract, tag="roll out")
                    if nxt is not None and nxt != contract and q and self.securities[nxt].price > 0:
                        self.market_order(nxt, q, tag="roll in")
                        contract = nxt
                        self.rolls += 1
                    else:
                        self.roll_fails += 1
                        del self.held[e]
                        continue
                self.held[e] = [contract, age]
            elif px > c[-TREND:].mean() and rsi(c, 2) < RSI_IN:
                ct = self.target.get(e)
                if ct is None or self.securities[ct].price <= 0:
                    self.no_target += 1
                    continue
                sec = self.securities[ct]
                q = int(self.portfolio.total_portfolio_value * NOTIONAL_PER_SIGNAL
                        / (sec.price * sec.symbol_properties.contract_multiplier))
                if q > 0:
                    self.market_order(ct, q, tag=f"entry rsi2 {e.value}")
                    self.held[e] = [ct, 0]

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
        self.set_runtime_statistic("Rolls", str(self.rolls))
        self.set_runtime_statistic("RollFails", str(self.roll_fails))
        self.set_runtime_statistic("NoTarget", str(self.no_target))
        self.set_runtime_statistic("SameDayBars", str(self.same_day))
