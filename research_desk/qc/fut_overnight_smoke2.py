# QuantConnect (LEAN) MEASUREMENT smoke, no orders, no returns: is each contract's minute-bar clock
# in ET? On two 08:30 ET releases (NFP 2024-01-05, CPI 2024-01-11) the highest-volume minute between
# 07:00 and 10:00 (algorithm clock) should start at 08:30 for MES, MNQ and ZN. Smoke 1 (run
# 50593587940) showed ZN's daily halt at hour 16 while MES / MNQ halt at 17. Research only.
from AlgorithmImports import *

START, END = (2024, 1, 5), (2024, 1, 11)
DAYS = ("2024-01-05", "2024-01-11")


class FutOvernightSmoke2(QCAlgorithm):
    def initialize(self):
        self.set_start_date(*START)
        self.set_end_date(*END)
        self.set_cash(100_000)
        self.sym = {}
        for name, tk in (("MES", Futures.Indices.MICRO_SP_500_E_MINI), ("MNQ", Futures.Indices.MICRO_NASDAQ_100_E_MINI),
                         ("ZN", Futures.Financials.Y_10_TREASURY_NOTE)):
            f = self.add_future(tk, Resolution.MINUTE, data_mapping_mode=DataMappingMode.OPEN_INTEREST,
                                contract_depth_offset=0, extended_market_hours=True)
            self.sym[name] = f.symbol
        self.best = {}
        self.set_runtime_statistic("time_zone", str(self.time_zone))

    def on_data(self, slice):
        for name, s in self.sym.items():
            if not slice.bars.contains_key(s):
                continue
            b = slice.bars[s]
            d = b.time.strftime("%Y-%m-%d")
            if d in DAYS and 7 <= b.time.hour < 10:
                k = (name, d)
                if k not in self.best or b.volume > self.best[k][0]:
                    self.best[k] = (float(b.volume), b.time.strftime("%H:%M"), b.end_time.strftime("%H:%M"))

    def on_end_of_algorithm(self):
        for (name, d), (v, t, e) in sorted(self.best.items()):
            self.set_runtime_statistic(f"{name}_{d}", f"max-volume bar starts {t} ends {e} (v={v:.0f})")
