# QuantConnect (LEAN) SMOKE algorithm, no orders, no P&L: can a QC algorithm read a daily SPY
# option-universe snapshot (open interest + implied vol per contract, as of the prior close)
# cheaply enough to compute net GEX with market_levels each morning?
# Window: 2024-01-02..2024-01-05 (data-existence counts and the GEX number only; no returns).
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
from market_levels import gex_universe, net_gex, gamma_flip, walls, max_oi_strike


class GexSmoke(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2024, 1, 2)
        self.set_end_date(2024, 1, 5)
        self.set_cash(1_000_000)
        self.spy = self.add_equity("SPY", Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
        self.out = []
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.at(9, 35), self.look)

    def look(self):
        spot = self.securities[self.spy].price
        today = self.time.date()
        try:
            chain = self.option_chain(self.spy)
            rows = list(chain)
        except Exception as e:
            self.out.append(f"{today},option_chain_error={type(e).__name__}:{str(e)[:120]}")
            return
        snap, n_oi, n_iv = [], 0, 0
        for c in rows:
            oi = getattr(c, "open_interest", None)
            iv = getattr(c, "implied_volatility", None)
            n_oi += 1 if oi else 0
            n_iv += 1 if iv else 0
            days = (c.expiry.date() - today).days
            snap.append({"right": "C" if c.right == OptionRight.CALL else "P", "strike": float(c.strike),
                         "t": max(days, 0.25) / 365.0, "iv": float(iv or 0), "oi": float(oi or 0), "days": days})
        uni = gex_universe(snap, spot)
        same = [c for c in snap if c["days"] == 0]
        self.out.append(f"{today},spot={spot:.2f},contracts={len(rows)},with_oi={n_oi},with_iv={n_iv},"
                        f"universe={len(uni)},gex={net_gex(uni, spot):.3e},flip={gamma_flip(uni, spot)},"
                        f"walls={walls(same, spot)},max_oi={max_oi_strike(same, spot)},n_0dte={len(same)}")

    def on_end_of_algorithm(self):
        for ln in self.out:
            self.log("GEX," + ln)
        self.set_runtime_statistic("days", str(len(self.out)))
