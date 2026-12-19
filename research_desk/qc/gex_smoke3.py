# QuantConnect (LEAN) SMOKE algorithm, no orders, no P&L: per session, how far is market_levels
# gamma (t = (expiry - prior trading day) / 365, QC implied_volatility, prior-close underlying)
# from QC's own published gamma? Median |ours / QC - 1| over the 20 near-ATM contracts with
# <= 7 days to expiry. Proposed rule: a session over 2% is flagged and kept out of GEX cells.
# 2024-01-02..2024-01-31: Mondays, the session after New Year and the session after MLK day.
# Output in runtime statistics (QC caps logs at 100 KB per day).
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import statistics
from market_levels import bs_gamma

FLAG = 0.02


class GexSmoke3(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2024, 1, 2)
        self.set_end_date(2024, 1, 31)
        self.set_cash(1_000_000)
        self.spy = self.add_equity("SPY", Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
        self.prev = None
        self.res = []
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.at(9, 35), self.look)

    def look(self):
        today = self.time.date()
        prev, self.prev = self.prev, today
        if prev is None:
            prev = today - timedelta(days=1)
            while prev.weekday() >= 5:
                prev -= timedelta(days=1)
        rows = list(self.option_chain(self.spy))
        errs = []
        cands = [c for c in rows if 0 <= (c.expiry.date() - today).days <= 7
                 and getattr(c, "implied_volatility", 0) and c.greeks is not None and c.greeks.gamma > 0]
        und = next((float(c.underlying_last_price) for c in cands if getattr(c, "underlying_last_price", 0)), 0.0)
        for c in sorted(cands, key=lambda c: abs(float(c.strike) - und))[:20]:
            t = (c.expiry.date() - prev).days / 365.0
            ours = bs_gamma(und, float(c.strike), t, float(c.implied_volatility))
            errs.append(abs(ours / float(c.greeks.gamma) - 1))
        med = statistics.median(errs) if errs else float("nan")
        self.res.append((today, (today - prev).days, med))

    def on_end_of_algorithm(self):
        flagged = [f"{d:%m%d}(gap{g})={m:.3f}" for d, g, m in self.res if not (m <= FLAG)]
        self.set_runtime_statistic("sessions", str(len(self.res)))
        self.set_runtime_statistic("flagged_over_2pct", (" ".join(flagged) or "none")[:199])
        for gap in sorted({g for _, g, _ in self.res}):
            ms = [m for _, g, m in self.res if g == gap]
            self.set_runtime_statistic(f"gap{gap}d", f"n={len(ms)} median_err={statistics.median(ms):.4f} max={max(ms):.4f}")
