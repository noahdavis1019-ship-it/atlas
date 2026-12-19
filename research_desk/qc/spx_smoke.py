# QuantConnect (LEAN) SMOKE algorithm, no orders, no P&L: does QC hold SPX (SPXW) 0DTE option
# minute quotes, and how wide are they at 14:00? Also proves run_qc uploads market_levels.py.
# Window: 2024-01-02..2024-01-12 (discovery dates, data-existence counts only, no returns).
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import statistics
from market_levels import net_gex, value_area


class SpxSmoke(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2024, 1, 2)
        self.set_end_date(2024, 1, 12)
        self.set_cash(1_000_000)
        self.spx = self.add_index("SPX", Resolution.MINUTE).symbol
        opt = self.add_index_option(self.spx, "SPXW", Resolution.MINUTE)
        opt.set_filter(lambda u: u.include_weeklys().expiration(0, 0).strikes(-30, 30))
        self.canon = opt.symbol
        self.days = []
        self.schedule.on(self.date_rules.every_day(self.spx), self.time_rules.at(14, 0), self.look)
        self.chain = None

    def on_data(self, data):
        ch = data.option_chains.get(self.canon)
        if ch is not None:
            self.chain = ch

    def look(self):
        spot = self.securities[self.spx].price
        ch = self.chain
        today = self.time.date()
        cs = [c for c in ch if c.expiry.date() == today] if ch is not None else []
        quoted = [c for c in cs if c.bid_price > 0 and c.ask_price > 0]
        if not quoted or not spot:
            self.days.append((today, len(cs), 0, None, None))
            return
        atm = min(quoted, key=lambda c: abs(c.strike - spot))
        wing = [c for c in quoted if abs(c.strike - spot) >= 0.009 * spot]
        self.days.append((today, len(cs), len(quoted), atm.ask_price - atm.bid_price,
                          statistics.median(c.ask_price - c.bid_price for c in wing) if wing else None))

    def on_end_of_algorithm(self):
        for d, n, q, a, w in self.days:
            self.log(f"SPX0DTE,{d},contracts={n},quoted={q},atm_spread={a},wing_spread_med={w}")
        g = net_gex([{"right": "C", "strike": 100.0, "t": 1 / 252, "iv": 0.2, "oi": 10, "days": 1}], 100.0)
        va = value_area([(100.0, 100.0, 100.0, 5), (100.2, 100.2, 100.2, 1)], prior_close=100.0)
        self.set_runtime_statistic("market_levels_import", f"ok gex={g:.2f} poc={va['poc']:.3f}")
        self.set_runtime_statistic("days_with_0dte_quotes", f"{sum(1 for x in self.days if x[2] > 0)}/{len(self.days)}")
