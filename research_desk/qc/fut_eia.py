# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: intraday desk, non-equity futures event
# screen, family E/N (reports/futures_events_prereg_2026-12-19.md, approved 2026-12-19).
#   E1: EIA crude (WPSR, Wednesday 10:30 ET): follow the 10:30-10:35 move from the 10:35 open to
#       the 11:30 open. E2: the mirror (fade). Vehicle MCL; prices from the more liquid CL.
#   N1: EIA natural-gas storage (Thursday 10:30 ET): follow the 10:30-10:35 move to 11:30 in NG.
# Release days exclude weeks with a US federal holiday from Monday to the release day (EIA shifts
# the release); holidays from OPM 2024-25 plus 2025-01-09 (national day of mourning).
# Control for every rule: the same clock window on Mondays, Tuesdays and Fridays (no crude or gas
# release). The 10:30-10:35 move = close of the bar starting 10:34 vs close of the bar starting
# 10:29. Prices: back-adjusted (BACKWARDS_RATIO), open-interest-mapped front contracts. Costs:
# config.FUTURES_EVENT_COST_BPS (MCL 3.2, NG 4.2; a test pins them).
# Analysis: research_desk/futures_event_stats.py inside QC; verdicts to runtime statistics.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
from datetime import date, timedelta
import pandas as pd
from futures_event_stats import analyze

START, END = (2024, 1, 2), (2025, 6, 30)
COST = {"CL": 3.2, "NG": 4.2}  # config.FUTURES_EVENT_COST_BPS MCL (vehicle) and NG
HOLIDAYS = {date(2024, 1, 1), date(2024, 1, 15), date(2024, 2, 19), date(2024, 5, 27), date(2024, 6, 19),
            date(2024, 7, 4), date(2024, 9, 2), date(2024, 10, 14), date(2024, 11, 11), date(2024, 11, 28),
            date(2024, 12, 25), date(2025, 1, 1), date(2025, 1, 9), date(2025, 1, 20), date(2025, 2, 17),
            date(2025, 5, 26), date(2025, 6, 19)}
KEEP = {(10, 29), (10, 34), (10, 35), (11, 30)}   # bar START times (ET) the rules read


def holiday_week_through(d, weekday):
    """True when a federal holiday falls on Monday .. the given weekday of d's week."""
    mon = d - timedelta(days=d.weekday())
    return any(mon + timedelta(days=i) in HOLIDAYS for i in range(weekday + 1))


class FutEia(QCAlgorithm):
    def initialize(self):
        self.set_start_date(*START)
        self.set_end_date(*END)
        self.set_cash(100_000)
        self.sym = {}
        for name, tk in (("CL", Futures.Energies.CRUDE_OIL_WTI), ("NG", Futures.Energies.NATURAL_GAS)):
            f = self.add_future(tk, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.BACKWARDS_RATIO,
                                data_mapping_mode=DataMappingMode.OPEN_INTEREST, contract_depth_offset=0,
                                extended_market_hours=True)
            self.sym[name] = f.symbol
        self.px = {}  # (name, date) -> {(h, m): (open, close)}

    def on_data(self, slice):
        for name, s in self.sym.items():
            if slice.bars.contains_key(s):
                b = slice.bars[s]
                hm = (b.time.hour, b.time.minute)
                if hm in KEEP:
                    self.px.setdefault((name, b.time.date()), {})[hm] = (float(b.open), float(b.close))

    def _row(self, name, d, rule, side, ctl):
        p = self.px.get((name, d), {})
        if not KEEP <= set(p):
            return None
        mv = p[(10, 34)][1] / p[(10, 29)][1] - 1
        if mv == 0:
            return None
        g = side * (1 if mv > 0 else -1) * (p[(11, 30)][0] / p[(10, 35)][0] - 1) * 1e4
        return {"rule": rule, "date": pd.Timestamp(d), "gross": g, "cost": COST[name], "ctl": ctl}

    def on_end_of_algorithm(self):
        rows, cnt = [], {"crude_days": 0, "gas_days": 0, "ctl_days": 0, "holiday_weeks": 0}
        for (name, d) in sorted(self.px):
            wd = d.weekday()
            specs = []
            if name == "CL":
                if wd == 2:
                    if holiday_week_through(d, 2):
                        cnt["holiday_weeks"] += 1
                    else:
                        specs += [("E1", 1, False), ("E2", -1, False)]
                        cnt["crude_days"] += 1
                elif wd in (0, 1, 4):
                    specs += [("E1", 1, True), ("E2", -1, True)]
                    cnt["ctl_days"] += 1
            else:
                if wd == 3:
                    if not holiday_week_through(d, 3):
                        specs.append(("N1", 1, False))
                        cnt["gas_days"] += 1
                elif wd in (0, 1, 4):
                    specs.append(("N1", 1, True))
            for rule, side, ctl in specs:
                r = self._row(name, d, rule, side, ctl)
                if r is not None:
                    rows.append(r)
        self.set_runtime_statistic("days", ",".join(f"{k}={v}" for k, v in cnt.items()))
        for i, line in enumerate(analyze(rows, ["E1", "E2", "N1"])):
            self.log(line)
            self.set_runtime_statistic(f"L{i:02d}", line[:190])
