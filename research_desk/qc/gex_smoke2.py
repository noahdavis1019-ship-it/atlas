# QuantConnect (LEAN) SMOKE algorithm, no orders, no P&L: which time-to-expiry convention makes
# market_levels.bs_gamma(spot, K, t, QC implied_volatility) match QC's own published gamma in the
# daily option-universe snapshot? Logs both for a sample of contracts, 2024-01-02..2024-01-03.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
from market_levels import bs_gamma


class GexSmoke2(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2024, 1, 2)
        self.set_end_date(2024, 1, 3)
        self.set_cash(1_000_000)
        self.spy = self.add_equity("SPY", Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
        self.out = []
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.at(9, 35), self.look)

    def look(self):
        today = self.time.date()
        rows = list(self.option_chain(self.spy))
        spot = self.securities[self.spy].price
        near = sorted((c for c in rows if (c.expiry.date() - today).days <= 7 and getattr(c, "implied_volatility", 0)),
                      key=lambda c: abs(float(c.strike) - spot))[:12]
        for c in near:
            iv = float(c.implied_volatility)
            g_qc = float(c.greeks.gamma) if getattr(c, "greeks", None) is not None else float("nan")
            und = float(getattr(c, "underlying_last_price", 0) or 0)
            k, dd = float(c.strike), (c.expiry.date() - today).days
            cands = {f"cal{dd}+1": (dd + 1) / 365.0, f"cal{dd}": max(dd, 0.25) / 365.0,
                     f"td{dd}+1": (dd + 1) / 252.0}
            s0 = und or spot
            vals = ",".join(f"{n}={bs_gamma(s0, k, t, iv):.5f}" for n, t in cands.items())
            self.out.append(f"{today},K={k},{'C' if c.right == OptionRight.CALL else 'P'},days={dd},iv={iv:.4f},"
                            f"und={und:.2f},spot={spot:.2f},qc_gamma={g_qc:.5f},{vals}")

    def on_end_of_algorithm(self):
        for ln in self.out:
            self.log("G2," + ln)
        self.set_runtime_statistic("lines", str(len(self.out)))
