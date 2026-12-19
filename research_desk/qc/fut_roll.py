# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: intraday desk, non-equity futures event
# screen, family R (reports/futures_events_prereg_2026-12-19.md, approved 2026-12-19).
#   R1: commodity-index (GSCI) roll, business days 5-9 of each month: index funds sell the front
#       CL contract and buy the next, so the front underperforms. Short front / long second,
#       close to close on each roll day (the same two contracts both days). Control: the same
#       spread on non-roll days. Cost: 2 legs x config.FUTURES_EVENT_COST_BPS["CL"] = 3.6 bps per
#       round trip, charged once per roll (held through the window) = 0.72 bps per roll-day row;
#       control rows are charged the same so the comparison is like for like.
# "Close" = the bar ending 14:30 ET (NYMEX crude settlement). Business day of month = the count of
# CL sessions in the month with a close. A row is skipped when yesterday's front has left the chain.
# Head of desk: also report the median front + second bid-ask on roll days (sanity-check the cost).
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import statistics
import pandas as pd
from futures_event_stats import analyze

START, END = (2023, 12, 1), (2025, 7, 15)
WIN = (pd.Timestamp("2024-01-02"), pd.Timestamp("2025-06-30"))
LEG = 1.8   # config.FUTURES_EVENT_COST_BPS["CL"]
ROLL_DAYS = range(5, 10)


class FutRoll(QCAlgorithm):
    def initialize(self):
        self.set_start_date(*START)
        self.set_end_date(*END)
        self.set_cash(100_000)
        f = self.add_future(Futures.Energies.CRUDE_OIL_WTI, Resolution.MINUTE, extended_market_hours=True)
        f.set_filter(lambda u: u.expiration(0, 120))
        self.cl = f.symbol
        self.snap = {}  # date -> {"pair": (front, second), "px": {symbol: price}, "ba": bps}

    def on_data(self, slice):
        if not (self.time.hour == 14 and self.time.minute == 30):
            return
        for kv in slice.future_chains:
            if kv.key != self.cl:
                continue
            cs = sorted((c for c in kv.value if c.last_price > 0), key=lambda c: c.expiry)
            if len(cs) < 2:
                return
            d = self.time.date()
            f, s = cs[0], cs[1]
            ba = float("nan")
            if f.bid_price > 0 and f.ask_price > 0 and s.bid_price > 0 and s.ask_price > 0:
                ba = ((f.ask_price - f.bid_price) / f.last_price + (s.ask_price - s.bid_price) / s.last_price) * 1e4
            self.snap[d] = {"pair": (f.symbol, s.symbol), "px": {c.symbol: float(c.last_price) for c in cs[:4]},
                            "ba": ba}

    def on_end_of_algorithm(self):
        days = sorted(self.snap)
        bd, last_m, n = {}, None, 0
        for d in days:
            n = n + 1 if (d.year, d.month) == last_m else 1
            last_m = (d.year, d.month)
            bd[d] = n
        rows, skipped, roll_ba = [], 0, []
        for a, b in zip(days, days[1:]):
            f, s = self.snap[a]["pair"]
            pa, pb = self.snap[a]["px"], self.snap[b]["px"]
            if f not in pb or s not in pb:
                skipped += 1
                continue
            g = (-(pb[f] / pa[f] - 1) + (pb[s] / pa[s] - 1)) * 1e4
            roll = bd[b] in ROLL_DAYS
            rows.append({"rule": "R1", "date": pd.Timestamp(b), "gross": g, "cost": 2 * LEG / len(ROLL_DAYS),
                         "ctl": not roll})
            if roll and WIN[0] <= pd.Timestamp(b) <= WIN[1] and self.snap[b]["ba"] == self.snap[b]["ba"]:
                roll_ba.append(self.snap[b]["ba"])
        rows = [r for r in rows if WIN[0] <= r["date"] <= WIN[1]]
        self.set_runtime_statistic("rows_skipped_front_expired", str(skipped))
        self.set_runtime_statistic("roll_bidask_median_bps",
                                   f"{statistics.median(roll_ba):.2f} (n={len(roll_ba)})" if roll_ba else "none")
        for i, line in enumerate(analyze(rows, ["R1"])):
            self.log(line)
            self.set_runtime_statistic(f"L{i:02d}", line[:190])
