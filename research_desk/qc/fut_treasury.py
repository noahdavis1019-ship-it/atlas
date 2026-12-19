# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: intraday desk, non-equity futures event
# screen, family T (reports/futures_events_prereg_2026-12-19.md, approved 2026-12-19).
# Treasury coupon-supply concession (Lou, Yan & Zhang 2013): dealers are paid to absorb supply,
# so yields rise into auctions and recover after.
#   T1: short ZN from the close before a cluster's first auction day to the close of its last
#       auction day. Control: short close-to-close on non-auction days.
#   T2: long ZN from the close of the cluster's last auction day to the next close. Control: long
#       close-to-close on non-auction days.
# Clusters: every nominal 2/3/5/7/10/20/30-year auction 2024-01..2025-06 (TreasuryDirect,
# catalysts/treasury_auctions.csv), auctions within 3 calendar days = one cluster; ':1' marks a
# cluster with a 10y or 30y auction (context split only, head of desk). "Close" = the 15:00 ET bar
# close of the back-adjusted (BACKWARDS_RATIO, open-interest mapped) front ZN contract; Treasury
# futures' settlement is at 15:00 ET. Cost: config.FUTURES_EVENT_COST_BPS["ZN"] (a test pins it).
# Analysis: research_desk/futures_event_stats.py inside QC; verdicts to runtime statistics.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import pandas as pd
from futures_event_stats import analyze

START, END = (2023, 12, 1), (2025, 7, 15)   # a margin either side; rows are kept to the window
WIN = (pd.Timestamp("2024-01-02"), pd.Timestamp("2025-06-30"))
COST = 1.7  # config.FUTURES_EVENT_COST_BPS["ZN"]
CLUSTERS = "20240109-20240111:1;20240117-20240117:0;20240123-20240125:0;20240206-20240208:1;20240221-20240221:0;20240226-20240227:0;20240311-20240313:1;20240319-20240319:0;20240325-20240327:0;20240409-20240411:1;20240417-20240417:0;20240423-20240425:0;20240507-20240509:1;20240522-20240522:0;20240528-20240529:0;20240610-20240613:1;20240618-20240618:0;20240625-20240627:0;20240709-20240711:1;20240717-20240717:0;20240723-20240725:0;20240806-20240808:1;20240821-20240821:0;20240827-20240829:0;20240910-20240912:1;20240917-20240917:0;20240924-20240926:0;20241008-20241010:1;20241023-20241023:0;20241028-20241029:0;20241104-20241106:1;20241120-20241120:0;20241125-20241127:0;20241210-20241212:1;20241217-20241217:0;20241223-20241226:0;20250106-20250108:1;20250122-20250122:0;20250127-20250128:0;20250211-20250213:1;20250219-20250219:0;20250224-20250226:0;20250311-20250313:1;20250318-20250318:0;20250325-20250327:0;20250408-20250410:1;20250416-20250416:0;20250422-20250424:0;20250505-20250508:1;20250521-20250521:0;20250527-20250529:0;20250610-20250612:1;20250616-20250616:0;20250624-20250626:0"


class FutTreasury(QCAlgorithm):
    def initialize(self):
        self.set_start_date(*START)
        self.set_end_date(*END)
        self.set_cash(100_000)
        f = self.add_future(Futures.Financials.Y_10_TREASURY_NOTE, Resolution.MINUTE,
                            data_normalization_mode=DataNormalizationMode.BACKWARDS_RATIO,
                            data_mapping_mode=DataMappingMode.OPEN_INTEREST, contract_depth_offset=0,
                            extended_market_hours=True)
        self.zn = f.symbol
        self.close = {}

    def on_data(self, slice):
        if slice.bars.contains_key(self.zn):
            b = slice.bars[self.zn]
            if b.end_time.hour == 15 and b.end_time.minute == 0:
                self.close[b.end_time.date()] = float(b.close)

    def on_end_of_algorithm(self):
        days = sorted(self.close)
        idx = {d: i for i, d in enumerate(days)}
        c = [self.close[d] for d in days]
        ret = lambda i, j: (c[j] / c[i] - 1) * 1e4  # noqa: E731
        rows, event_days, miss = [], set(), 0
        for tok in CLUSTERS.split(";"):
            span, flag = tok.split(":")
            a, b = (pd.Timestamp(x).date() for x in span.split("-"))
            if a not in idx or b not in idx:
                miss += 1
                continue
            i, j = idx[a], idx[b]
            event_days.update(days[i:j + 2])
            grp = "10y/30y" if flag == "1" else "2/3/5/7/20y"
            if i >= 1:
                rows.append({"rule": "T1", "date": pd.Timestamp(b), "gross": -ret(i - 1, j), "cost": COST,
                             "ctl": False, "group": grp})
            if j + 1 < len(days):
                rows.append({"rule": "T2", "date": pd.Timestamp(days[j + 1]), "gross": ret(j, j + 1),
                             "cost": COST, "ctl": False, "group": grp})
        for k in range(1, len(days)):
            if days[k] in event_days:
                continue
            r = ret(k - 1, k)
            for rule, side in (("T1", -1), ("T2", 1)):
                rows.append({"rule": rule, "date": pd.Timestamp(days[k]), "gross": side * r, "cost": COST, "ctl": True})
        rows = [r for r in rows if WIN[0] <= r["date"] <= WIN[1]]
        self.set_runtime_statistic("closes", str(len(days)))
        self.set_runtime_statistic("clusters_missing", str(miss))
        for i, line in enumerate(analyze(rows, ["T1", "T2"])):
            self.log(line)
            self.set_runtime_statistic(f"L{i:02d}", line[:190])
