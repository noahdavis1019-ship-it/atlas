# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: O2, the VIX futures basis (roll yield).
# Pre-registered with the head of desk 2026-12-20 (approved 06:54 UTC, "published first"); this header and bar
# committed before any run.
# PUBLISHED: Simon & Campasano, "The VIX Futures Basis: Evidence and Trading Strategies" (EFMA 2013 paper,
#   https://www.efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2013-Reading/papers/EFMA2013_0164_fullpaper.pdf;
#   doc card "The VIX Futures Basis (2026-12-20)" in Notion). Rules, verbatim from pp. 8, 13-14:
#   - daily roll = (front VIX futures price - VIX) / business days until that contract settles, using the
#     front contract with at least ten business days to settlement;
#   - SHORT when in contango and the daily roll exceeds .10; LONG when in backwardation and the daily roll is
#     less than -.10 (two-sided, as published);
#   - exit at the end of 5 business days; re-enter at the end of the next day the condition holds;
#   - trades in the last 15 minutes of the day. Here: 15:45, crossing the bid-ask (buy at the ask, sell at
#     the bid), as the paper charges costs on entry and exit.
#   - The mini-S&P hedge is optional in the paper; this run reports UNHEDGED only (head of desk: "unhedged first").
#   VIX spot: CBOE VIX index at 15:45 (add_index); if missing that minute, the prior CBOE close, counted.
# TWEAK (pre-registered; judged only if the published version fails, then needs t >= 3): short only, when
#   VIX < VIX3M AND VIX < its 20-day average (prior CBOE closes); cover when VIX > VIX3M or VIX >= 1.20 x its
#   20-day average. Held contract rolls to the next one when < 5 business days remain (counted).
# Vehicle: 1 VX contract ($1,000 per point); VXM (mini, $100 per point) is the small-account size, 1/10 of
#   every number. P&L in VIX points per contract, marked daily at 15:45 mids, entry/exit at bid/ask.
# BAR (pre-registered, per version): weekly P&L (all weeks, flat weeks = 0) mean > 0 and t >= 2; both halves
#   positive (2022-12..2024-11 / 2024-12..2026-11). KILL RULE: FAIL if the worst week loses more than
#   3 x 52 x the mean weekly gain (about three years of average gains in one week). Reported FIRST, per the
#   head of desk: worst week and max drawdown (points). Also: trades, longs vs shorts, per-trade mean.
# Window 2022-12-01..2026-11-30. Runtime statistics only. Research only: runs on QuantConnect, never on Atlas.
from AlgorithmImports import *
import math
import numpy as np

ROLL_IN = 0.10
HOLD_BD = 5
MIN_BD = 10
ROLL_OUT_BD = 5
VIX_MA, SPIKE = 20, 1.20
H1_END = date(2024, 11, 30)


def bdays(a, b):
    return int(np.busday_count(a, b))


class VixBasis(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2022, 11, 1)
        self.set_end_date(2026, 11, 30)
        self.set_cash(1_000_000)
        self.spy = self.add_equity("SPY", Resolution.MINUTE).symbol
        self.vx = self.add_future(Futures.Indices.VIX, Resolution.MINUTE).symbol
        try:
            self.vix_ix = self.add_index("VIX", Resolution.MINUTE).symbol
        except Exception:
            self.vix_ix = None
        self.cboe = {n: self.add_data(CBOE, n, Resolution.DAILY).symbol for n in ("VIX", "VIX3M")}
        self.closes = {"VIX": [], "VIX3M": []}
        self.pos = {"PUB": None, "TWEAK": None}
        self.daily = {"PUB": {}, "TWEAK": {}}      # date -> P&L points
        self.trades = {"PUB": [], "TWEAK": []}
        self.cnt = {}
        self.target = None
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.after_market_open(self.spy, 5), self.pick)
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.before_market_close(self.spy, 15), self.decide)

    def _n(self, k, by=1):
        self.cnt[k] = self.cnt.get(k, 0) + by

    def on_data(self, data):
        for n, sym in self.cboe.items():
            if data.contains_key(sym) and data[sym].value and data[sym].value > 0:
                self.closes[n].append(float(data[sym].value))

    def pick(self):
        today = self.time.date()
        ok = [c for c in self.future_chain_provider.get_future_contract_list(self.vx, self.time)
              if bdays(today, c.id.date.date()) >= MIN_BD]
        if not ok:
            self.target = None
            self._n("NoContract"); return
        c = min(ok, key=lambda s: s.id.date)
        self.add_future_contract(c, Resolution.MINUTE)
        self.target = c

    def _spot(self):
        if self.vix_ix is not None and self.securities[self.vix_ix].price > 0:
            return self.securities[self.vix_ix].price
        self._n("SpotFromPriorClose")
        return self.closes["VIX"][-1] if self.closes["VIX"] else None

    def _q(self, c):
        s = self.securities[c]
        return (s.bid_price, s.ask_price) if s.bid_price > 0 and s.ask_price > 0 else None

    def _mark(self, name, today):
        p = self.pos[name]
        if p is None:
            return
        q = self._q(p["c"])
        if q is None:
            self._n(f"{name}.NoQuote"); return
        m = (q[0] + q[1]) / 2
        self.daily[name][today] = self.daily[name].get(today, 0.0) + p["side"] * (m - p["mark"])
        p["mark"] = m

    def _close(self, name, today, why):
        p = self.pos[name]
        q = self._q(p["c"])
        if q is None:
            self._n(f"{name}.ExitNoQuote"); return False
        fill = q[1] if p["side"] < 0 else q[0]             # cover a short at the ask, sell a long at the bid
        m = (q[0] + q[1]) / 2
        self.daily[name][today] = self.daily[name].get(today, 0.0) + p["side"] * (fill - m)
        self.trades[name].append({"d": p["d0"], "side": p["side"], "pts": p["side"] * (fill - p["fill"])})
        self._n(f"{name}.exit.{why}")
        self.pos[name] = None
        return True

    def _open(self, name, c, side, today):
        q = self._q(c)
        if q is None:
            self._n(f"{name}.EntryNoQuote"); return
        fill = q[0] if side < 0 else q[1]                  # sell at the bid, buy at the ask
        m = (q[0] + q[1]) / 2
        self.daily[name][today] = self.daily[name].get(today, 0.0) + side * (m - fill)
        self.pos[name] = {"c": c, "side": side, "fill": fill, "mark": m, "d0": today}
        self._n(f"{name}.entries.{'short' if side < 0 else 'long'}")

    def decide(self):
        today = self.time.date()
        if today < date(2022, 12, 1) or self.target is None:
            return
        for name in self.pos:
            self._mark(name, today)
        spot = self._spot()
        q = self._q(self.target)
        if spot is None or q is None:
            self._n("NoSignalInputs"); return
        fut = (q[0] + q[1]) / 2
        roll = (fut - spot) / max(bdays(today, self.target.id.date.date()), 1)
        # PUBLISHED: 5-business-day hold, then re-enter at the next close the condition holds
        p = self.pos["PUB"]
        if p is not None and bdays(p["d0"], today) >= HOLD_BD:
            self._close("PUB", today, "5bd")
        elif p is None:
            if roll > ROLL_IN:
                self._open("PUB", self.target, -1, today)
            elif roll < -ROLL_IN:
                self._open("PUB", self.target, +1, today)
        # TWEAK: calm + contango short; cover on backwardation or spike; roll near settlement
        v, v3 = self.closes["VIX"], self.closes["VIX3M"]
        if len(v) >= VIX_MA and v3:
            ma = sum(v[-VIX_MA:]) / VIX_MA
            t = self.pos["TWEAK"]
            if t is not None:
                if v[-1] > v3[-1] or v[-1] >= SPIKE * ma:
                    self._close("TWEAK", today, "stress")
                elif bdays(today, t["c"].id.date.date()) < ROLL_OUT_BD and t["c"] != self.target:
                    if self._close("TWEAK", today, "roll"):
                        self._open("TWEAK", self.target, -1, today)
                        self._n("TWEAK.rolls")
            elif v[-1] < v3[-1] and v[-1] < ma:
                self._open("TWEAK", self.target, -1, today)

    def on_end_of_algorithm(self):
        for name in self.pos:
            if self.pos[name] is not None:
                self._n(f"{name}.OpenAtEnd")
                self._close(name, self.time.date(), "end")
        start = date(2022, 12, 1)
        for name in ("PUB", "TWEAK"):
            wk = {}
            d = start
            while d <= date(2026, 11, 30):                 # every week counts, flat weeks = 0
                wk.setdefault(d.isocalendar()[:2], 0.0)
                d += timedelta(days=7)
            for day, x in self.daily[name].items():
                wk[day.isocalendar()[:2]] = wk.get(day.isocalendar()[:2], 0.0) + x
            keys = sorted(wk)
            vals = [wk[k] for k in keys]
            n = len(vals)
            m = sum(vals) / n
            sd = math.sqrt(sum((x - m) ** 2 for x in vals) / (n - 1))
            tstat = m / (sd / math.sqrt(n)) if sd > 0 else float("nan")
            worst = min(vals)
            cum = peak = dd = 0.0
            for x in vals:
                cum += x
                peak = max(peak, cum)
                dd = min(dd, cum - peak)
            h1 = [wk[k] for k in keys if date.fromisocalendar(k[0], k[1], 1) <= H1_END]
            h2 = [wk[k] for k in keys if date.fromisocalendar(k[0], k[1], 1) > H1_END]
            avg = lambda a: sum(a) / len(a) if a else float("nan")
            kill = m > 0 and -worst > 3 * 52 * m
            self.set_runtime_statistic(f"{name}.1_tail", f"worst_week={worst:+.2f}pts maxDD={dd:.2f}pts "
                                       f"(x$1000 per VX, x$100 per VXM)")
            self.set_runtime_statistic(f"{name}.2_weekly", f"n={n} mean={m:+.3f}pts t={tstat:.2f} "
                                       f"h1={avg(h1):+.3f} h2={avg(h2):+.3f} total={sum(vals):+.1f}pts")
            tr = self.trades[name]
            sh = [x["pts"] for x in tr if x["side"] < 0]
            lo = [x["pts"] for x in tr if x["side"] > 0]
            self.set_runtime_statistic(f"{name}.3_trades", f"n={len(tr)} short n={len(sh)} mean={avg(sh):+.3f} "
                                       f"long n={len(lo)} mean={avg(lo):+.3f}")
            ok = m > 0 and tstat >= 2 and avg(h1) > 0 and avg(h2) > 0 and not kill
            self.set_runtime_statistic(f"BAR.{name}", ("PASS" if ok else "FAIL") + (" (KILL RULE)" if kill else ""))
        self.set_runtime_statistic("counts", ",".join(f"{k}={v}" for k, v in sorted(self.cnt.items())))
