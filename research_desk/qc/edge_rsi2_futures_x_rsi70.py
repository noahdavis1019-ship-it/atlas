# QuantConnect (LEAN) backtest: the RSI(2) index dip-buy (edge_rsi2_dip.py) traded on MICRO index
# futures, the vehicle Noah uses. edge_rsi2_dip on SPY/QQQ/IWM/DIA, 2022-12 to 2026-11: 166 trades,
# +0.55% a trade net, 73% winners, every year and every index positive, max DD 4.4%, in the market
# only ~15% of the time. Futures let the notional per signal be larger.
# Rule (unchanged): at 15:45, if the ETF is above its 200-day average and RSI(2) with today's price
# as the close is under 10, buy; sell at 15:45 when the ETF is above its 5-day average or after 10
# sessions.
# Second version (2026-12-18). The swing desk's audit of the first metals run (92dbc46) found two
# mechanics faults the index run shares: (1) OPEN_INTEREST mapping on micros left positions in
# expiring, thin contracts, and the roll-in never fired (9 roll outs, 0 roll ins); (2) the signal
# ran on a BACKWARDS_RATIO close list that jumps at rolls, with futures-session daily closes, so it
# fired on days the ETF rule did not. Fixes: the signal is computed on the ETF itself (the rule is
# defined there) from self.history each day; the contract is chosen from the chain explicitly, the
# nearest one whose roll deadline is more than ENTRY_BUFFER days away; a held contract is rolled
# to the next one at its deadline.
# Pre-registered bar (unchanged from the first run, set before it): CAGR >= 10%, max drawdown
# <= 20%, each half (2023-2024, 2025-2026) positive by the Y#### runtime statistics.
# EXIT VARIANT X-RSI70 (swing desk, 2026-12-18, pre-registered with the head of desk, approved
# 2026-12-18 10:15 UTC, before any run). Copy of edge_rsi2_futures_f_none.py (the unfiltered v2 rule
# with sub-period statistics) with ONE change, the exit:
#   v2      : sell at 15:45 when the ETF close is above its 5-day average, or after 10 sessions
#   X-RSI70 : sell at 15:45 when RSI(2) of the ETF (today's price as the close) is above 70, or after
#             10 sessions. Entry, trend filter, sizing, contracts and rolls are unchanged.
# Mechanism: the 5-day-average exit often sells on the first up-day; RSI(2) > 70 waits until the bounce
# is overbought, so the trade holds longer into the reversion.
# Bar (pre-registered), against f_none (2026-12-18-edge_rsi2_futures_f_none.json):
#   1. CAGR/DD on the full window >= v2's 1.167
#   2. P2 (2025-07-01 on) mean per trade >= v2's +0.806%
#   3. max drawdown <= v2's 12.0% + 1 point (13.0%)
#   4. fails if the gain over v2 comes only from 2026: Y2023..Y2025 must not all be worse than v2s
#      (+1.8%, +17.0%, +8.5%; v2 CAGR 14.005%, DD 12.000%, P2 mean +0.806% read from f_none json)
# Exposure (head of desk addition): report the mean hold in sessions. v2's is 3.53 sessions (166 exits
# in the f_none orders file, weekday count, measured 2026-12-18). If X-RSI70's mean hold is more than
# 30% longer (> 4.59), it is also compared with the 0.42x buy-and-hold benchmark scaled to its new
# exposure: in the drift test timing edge counts, extra exposure does not.
# Extra runtime statistics: Exit, MeanHoldSessions, MaxHoldExits (exits forced by the 10-session cap).
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
from datetime import timedelta, datetime
import numpy as np

# ETF that carries the signal -> micro future that carries the trade
PAIRS = [("SPY", Futures.Indices.MICRO_SP_500_E_MINI), ("QQQ", Futures.Indices.MICRO_NASDAQ_100_E_MINI),
         ("IWM", Futures.Indices.MICRO_RUSSELL_2000_E_MINI), ("DIA", Futures.Indices.MICRO_DOW_30_E_MINI)]
ACTIVE_MONTHS = None  # index micros list only the quarterly months, all liquid
METAL = False         # index contracts settle in cash at expiry: deadline counts from expiry
RSI_IN = 10       # Connors' entry, as edge_rsi2_dip
TREND = 200
EXIT_SMA = 5
MAX_HOLD = 10
NOTIONAL_PER_SIGNAL = 0.75  # unchanged from the first run so the two compare like for like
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


FILTER = "none"
EXIT = "rsi70"   # "sma5" reproduces v2
RSI_OUT = 70
P2_START = datetime(2025, 7, 1)
ATR_N, ATR_LOOK = 14, 252


class EdgeRsi2FuturesExitRsi70(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 12, 1)
        self.set_end_date(2026, 11, 30)
        self.set_cash(100_000)
        self.pairs = []
        for etf, fut in PAIRS:
            e = self.add_equity(etf, Resolution.MINUTE).symbol
            f = self.add_future(fut, Resolution.MINUTE).symbol  # canonical, used for the chain only
            self.pairs.append((e, f))
        self.held = {}
        self.holds, self.cap_exits = [], 0
        self.open_px, self.trades, self.p2_trades = {}, [], []
        self.p2_v0 = self.p2_peak = None
        self.p2_dd = 0.0    # etf -> [contract, age]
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
        self._p2_mark()
        ctx = {}
        for e, f in self.pairs:
            px = self.securities[e].price
            hist = self.history(e, max(TREND, ATR_LOOK + ATR_N) + 5, Resolution.DAILY)
            if px <= 0 or len(hist) < TREND:
                continue
            if hist.index[-1][-1].date() == self.time.date():
                hist = hist.iloc[:-1]
                self.same_day += 1
            c = np.append(hist["close"].values, px)
            ctx[e] = (px, c, hist)
        broad = sum(1 for (px, c, h) in ctx.values() if rsi(c, 2) < RSI_IN)
        for e, f in self.pairs:
            if e not in ctx:
                continue
            px, c, hist = ctx[e]
            if e in self.held:
                contract, age = self.held[e]
                age += 1
                hit = rsi(c, 2) > RSI_OUT if EXIT == "rsi70" else px > c[-EXIT_SMA:].mean()
                if hit or age >= MAX_HOLD:
                    self.holds.append(age)
                    self.cap_exits += 0 if hit else 1
                    self._close_trade(e, contract)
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
            elif px > c[-TREND:].mean() and rsi(c, 2) < RSI_IN and self._filter_ok(broad, hist):
                ct = self.target.get(e)
                if ct is None or self.securities[ct].price <= 0:
                    self.no_target += 1
                    continue
                sec = self.securities[ct]
                q = int(self.portfolio.total_portfolio_value * NOTIONAL_PER_SIGNAL
                        / (sec.price * sec.symbol_properties.contract_multiplier))
                if q > 0:
                    self.market_order(ct, q, tag=f"entry rsi2 {e.value}")
                    self.open_px[e] = (self.time, sec.price)
                    self.held[e] = [ct, 0]

    def _filter_ok(self, broad, hist):
        if FILTER == "broad":
            return broad >= 2
        if FILTER == "atr":
            h, l, cl = hist["high"].values, hist["low"].values, hist["close"].values
            if len(cl) < ATR_LOOK + ATR_N + 1:
                return False
            tr = np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - cl[:-1]), abs(l[1:] - cl[:-1])))
            atrp = np.convolve(tr, np.ones(ATR_N) / ATR_N, mode="valid") / cl[ATR_N:]
            return atrp[-1] > np.median(atrp[-ATR_LOOK:])
        return True

    def _close_trade(self, e, contract):
        t0 = self.open_px.pop(e, None)
        px = self.securities[contract].price
        if t0 and px > 0:
            r = px / t0[1] - 1
            self.trades.append(r)
            if t0[0] >= P2_START:
                self.p2_trades.append(r)

    def _p2_mark(self):
        v = self.portfolio.total_portfolio_value
        if self.time >= P2_START:
            if self.p2_v0 is None:
                self.p2_v0 = self.p2_peak = v
            self.p2_peak = max(self.p2_peak, v)
            self.p2_dd = min(self.p2_dd, v / self.p2_peak - 1)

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
        mean = lambda x: sum(x) / len(x) * 100 if x else float("nan")
        self.set_runtime_statistic("Filter", FILTER)
        self.set_runtime_statistic("Exit", EXIT)
        self.set_runtime_statistic("MeanHoldSessions", f"{sum(self.holds) / len(self.holds):.2f}" if self.holds else "nan")
        self.set_runtime_statistic("MaxHoldExits", str(self.cap_exits))
        self.set_runtime_statistic("AllTrades", str(len(self.trades)))
        self.set_runtime_statistic("MeanTradePct", f"{mean(self.trades):+.3f}%")
        self.set_runtime_statistic("P2_Trades", str(len(self.p2_trades)))
        self.set_runtime_statistic("P2_MeanTradePct", f"{mean(self.p2_trades):+.3f}%")
        if self.p2_v0:
            self.set_runtime_statistic("P2_Return", f"{(v / self.p2_v0 - 1) * 100:+.2f}%")
            self.set_runtime_statistic("P2_MaxDD", f"{self.p2_dd * 100:.2f}%")
        self.set_runtime_statistic("Rolls", str(self.rolls))
        self.set_runtime_statistic("RollFails", str(self.roll_fails))
        self.set_runtime_statistic("NoTarget", str(self.no_target))
        self.set_runtime_statistic("SameDayBars", str(self.same_day))
