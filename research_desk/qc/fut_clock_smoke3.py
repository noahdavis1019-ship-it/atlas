# QuantConnect (LEAN) MEASUREMENT smoke, no orders, no returns: minute-bar clock offset per contract.
# Smoke 2 (run after 50593587940): ZN's 08:30 ET release volume peak is labelled 07:30, MES/MNQ 08:30.
# Check the other contracts the desk's closed screens used, at known release minutes:
#   ZN in summer (NFP 2024-07-05, 08:30 ET) - does DST change the offset?
#   CL on EIA crude Wednesday 2024-01-10 and 2024-07-10 (10:30 ET)
#   NG on EIA gas Thursday 2024-01-11 and 2024-07-11 (10:30 ET)
#   GC on NFP 2024-01-05 and 2024-07-05 (08:30 ET)
# Reports the highest-volume minute 06:00-12:00 (algorithm clock) per contract and day. Research only.
from AlgorithmImports import *

START, END = (2024, 1, 4), (2024, 7, 12)
CHECK = {"ZN": ("2024-01-05", "2024-07-05"), "CL": ("2024-01-10", "2024-07-10"),
         "NG": ("2024-01-11", "2024-07-11"), "GC": ("2024-01-05", "2024-07-05")}


class FutClockSmoke3(QCAlgorithm):
    def initialize(self):
        self.set_start_date(*START)
        self.set_end_date(*END)
        self.set_cash(100_000)
        tk = {"ZN": Futures.Financials.Y_10_TREASURY_NOTE, "CL": Futures.Energies.CRUDE_OIL_WTI,
              "NG": Futures.Energies.NATURAL_GAS, "GC": Futures.Metals.GOLD}
        self.sym = {n: self.add_future(t, Resolution.MINUTE, data_mapping_mode=DataMappingMode.OPEN_INTEREST,
                                       contract_depth_offset=0, extended_market_hours=True).symbol
                    for n, t in tk.items()}
        self.best = {}

    def on_data(self, slice):
        for name, s in self.sym.items():
            if not slice.bars.contains_key(s):
                continue
            b = slice.bars[s]
            d = b.time.strftime("%Y-%m-%d")
            if d in CHECK[name] and 6 <= b.time.hour < 12:
                k = (name, d)
                if k not in self.best or b.volume > self.best[k][0]:
                    self.best[k] = (float(b.volume), b.time.strftime("%H:%M"))

    def on_end_of_algorithm(self):
        for (name, d), (v, t) in sorted(self.best.items()):
            self.set_runtime_statistic(f"{name}_{d}", f"max-volume bar starts {t} (v={v:.0f})")
