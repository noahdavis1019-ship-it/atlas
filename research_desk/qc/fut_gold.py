# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: intraday desk, non-equity futures event
# screen, family G (reports/futures_events_prereg_2026-12-19.md, approved 2026-12-19).
#   G1: short gold over the 30 minutes before the LBMA PM auction (15:00 London): entry at the
#       open of the bar starting T-30, exit at the open of the bar starting T (T = 15:00 London in
#       ET, converted per date, so the DST-mismatch weeks are right). Control: the same 30 minutes
#       one hour earlier (T-90 -> T-60) on the same days; every UK business day is a fix day.
# Days: weekdays that are not UK (England) bank holidays, 2024-25 (gov.uk list, hard-coded).
# Prices: back-adjusted (BACKWARDS_RATIO), open-interest-mapped front GC; vehicle MGC, cost
# config.FUTURES_EVENT_COST_BPS["MGC"] = 0.9 (a test pins it).
# Analysis: research_desk/futures_event_stats.py inside QC; verdicts to runtime statistics.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import pandas as pd
from futures_event_stats import analyze

START, END = (2024, 1, 2), (2025, 6, 30)
COST = 0.9  # config.FUTURES_EVENT_COST_BPS["MGC"]
UK_HOLIDAYS = {date(2024, 1, 1), date(2024, 3, 29), date(2024, 4, 1), date(2024, 5, 6), date(2024, 5, 27),
               date(2024, 8, 26), date(2024, 12, 25), date(2024, 12, 26), date(2025, 1, 1), date(2025, 4, 18),
               date(2025, 4, 21), date(2025, 5, 5), date(2025, 5, 26)}
LDN, NY = ZoneInfo("Europe/London"), ZoneInfo("America/New_York")


def fix_et(d):
    """15:00 London on date d, as a naive New York time (QC's algorithm clock)."""
    return datetime(d.year, d.month, d.day, 15, 0, tzinfo=LDN).astimezone(NY).replace(tzinfo=None)


class FutGold(QCAlgorithm):
    def initialize(self):
        self.set_start_date(*START)
        self.set_end_date(*END)
        self.set_cash(100_000)
        f = self.add_future(Futures.Metals.GOLD, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.BACKWARDS_RATIO,
                            data_mapping_mode=DataMappingMode.OPEN_INTEREST, contract_depth_offset=0,
                            extended_market_hours=True)
        self.gc = f.symbol
        self.opens = {}  # date -> {bar start (naive ET): open}
        self.want = {}

    def on_data(self, slice):
        if not slice.bars.contains_key(self.gc):
            return
        b = slice.bars[self.gc]
        d = b.time.date()
        if d not in self.want:
            t = fix_et(d)
            self.want[d] = {t - timedelta(minutes=m) for m in (0, 30, 60, 90)}
        if b.time in self.want[d]:
            self.opens.setdefault(d, {})[b.time] = float(b.open)

    def on_end_of_algorithm(self):
        rows, skipped = [], 0
        for d, o in sorted(self.opens.items()):
            if d.weekday() >= 5 or d in UK_HOLIDAYS:
                continue
            t = fix_et(d)
            k = [t - timedelta(minutes=m) for m in (90, 60, 30, 0)]
            if not all(x in o for x in k):
                skipped += 1
                continue
            rows.append({"rule": "G1", "date": pd.Timestamp(d), "gross": -(o[k[3]] / o[k[2]] - 1) * 1e4,
                         "cost": COST, "ctl": False})
            rows.append({"rule": "G1", "date": pd.Timestamp(d), "gross": -(o[k[1]] / o[k[0]] - 1) * 1e4,
                         "cost": COST, "ctl": True})
        self.set_runtime_statistic("days_missing_bars", str(skipped))
        for i, line in enumerate(analyze(rows, ["G1"])):
            self.log(line)
            self.set_runtime_statistic(f"L{i:02d}", line[:190])
