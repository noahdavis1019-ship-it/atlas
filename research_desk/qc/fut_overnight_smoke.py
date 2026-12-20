# QuantConnect (LEAN) MEASUREMENT smoke, no orders, no returns: does QC's CME minute data cover the
# Globex overnight and pre-market session for MES / MNQ / ZN? (head of desk, 2026-12-19: verify
# extended-hours coverage before the overnight screen runs). Counts minute bars per ET hour over two
# weeks of January 2024 and reports them in runtime statistics. Research only.
from AlgorithmImports import *

START, END = (2024, 1, 2), (2024, 1, 12)


class FutOvernightSmoke(QCAlgorithm):
    def initialize(self):
        self.set_start_date(*START)
        self.set_end_date(*END)
        self.set_cash(100_000)
        self.sym = {}
        for name, tk in (("MES", Futures.Indices.MICRO_SP_500_E_MINI), ("MNQ", Futures.Indices.MICRO_NASDAQ_100_E_MINI),
                         ("ZN", Futures.Financials.Y_10_TREASURY_NOTE)):
            f = self.add_future(tk, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.BACKWARDS_RATIO,
                                data_mapping_mode=DataMappingMode.OPEN_INTEREST, contract_depth_offset=0,
                                extended_market_hours=True)
            self.sym[name] = f.symbol
        self.n = {k: [0] * 24 for k in self.sym}
        self.days = {k: set() for k in self.sym}

    def on_data(self, slice):
        for name, s in self.sym.items():
            if slice.bars.contains_key(s):
                t = slice.bars[s].time
                self.n[name][t.hour] += 1
                self.days[name].add(t.date())

    def on_end_of_algorithm(self):
        for name, h in self.n.items():
            self.set_runtime_statistic(f"{name}_bars_by_ET_hour", ",".join(f"{i}:{c}" for i, c in enumerate(h)))
            self.set_runtime_statistic(f"{name}_days", str(len(self.days[name])))
