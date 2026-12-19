# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: intraday desk, E1v, the ONE validation test
# of E1 allowed by head of desk (2026-12-19), after E1 failed discovery at t_day 1.98
# (reports/futures_events_results_2026-12-19.md, run 50544777784).
# Frozen exactly as E1 (qc/fut_eia.py): EIA crude (WPSR, Wednesday 10:30 ET), follow the 10:30-10:35
# move from the 10:35 open to the 11:30 open; vehicle MCL at config.FUTURES_EVENT_COST_BPS["MCL"] =
# 3.2 bps; weeks with a US federal holiday Monday..Wednesday excluded; control = the same clock window
# on Mondays, Tuesdays and Fridays; prices from the back-adjusted, open-interest-mapped front CL.
# WINDOW: VALIDATION 2025-07-01..2025-12-31 only. No discovery dates, no holdout dates.
# BAR (one-sided, direction pre-specified; head of desk): n >= 20, net mean > 0, t_day >= 1.7
# (date-clustered), and the net mean beats the control's. A fail closes E1 for good; a pass earns a
# paper / holdout look only, not deployment.
# Federal holidays 2025-H2 (OPM): Jul 4, Sep 1, Oct 13, Nov 11, Nov 27, Dec 25.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
from datetime import date, timedelta
import math
import statistics

START, END = (2025, 7, 1), (2025, 12, 31)
COST = 3.2  # config.FUTURES_EVENT_COST_BPS["MCL"]
N_MIN, T_MIN = 20, 1.7
HOLIDAYS = {date(2025, 7, 4), date(2025, 9, 1), date(2025, 10, 13), date(2025, 11, 11), date(2025, 11, 27),
            date(2025, 12, 25)}
KEEP = {(10, 29), (10, 34), (10, 35), (11, 30)}   # bar START times (ET) the rule reads


def holiday_week_through(d, weekday):
    """True when a federal holiday falls on Monday .. the given weekday of d's week."""
    mon = d - timedelta(days=d.weekday())
    return any(mon + timedelta(days=i) in HOLIDAYS for i in range(weekday + 1))


def e1_gross(p):
    """E1's row, as in qc/fut_eia.py: follow the 10:30-10:35 move, 10:35 open -> 11:30 open, bps."""
    mv = p[(10, 34)][1] / p[(10, 29)][1] - 1
    if mv == 0:
        return None
    return (1 if mv > 0 else -1) * (p[(11, 30)][0] / p[(10, 35)][0] - 1) * 1e4


def t_day(vals_by_date):
    m = [statistics.mean(v) for v in vals_by_date.values()]
    if len(m) < 2:
        return float("nan")
    sd = statistics.stdev(m)
    return statistics.mean(m) / (sd / math.sqrt(len(m))) if sd > 0 else float("nan")


class FutEiaVal(QCAlgorithm):
    def initialize(self):
        self.set_start_date(*START)
        self.set_end_date(*END)
        self.set_cash(100_000)
        f = self.add_future(Futures.Energies.CRUDE_OIL_WTI, Resolution.MINUTE,
                            data_normalization_mode=DataNormalizationMode.BACKWARDS_RATIO,
                            data_mapping_mode=DataMappingMode.OPEN_INTEREST, contract_depth_offset=0,
                            extended_market_hours=True)
        self.cl = f.symbol
        self.px = {}

    def on_data(self, slice):
        if slice.bars.contains_key(self.cl):
            b = slice.bars[self.cl]
            hm = (b.time.hour, b.time.minute)
            if hm in KEEP:
                self.px.setdefault(b.time.date(), {})[hm] = (float(b.open), float(b.close))

    def on_end_of_algorithm(self):
        ev, ct, skipped = {}, [], {"holiday_week": 0, "missing_bars": 0}
        for d, p in sorted(self.px.items()):
            wd = d.weekday()
            if wd not in (0, 1, 2, 4):
                continue
            if wd == 2 and holiday_week_through(d, 2):
                skipped["holiday_week"] += 1
                continue
            if not KEEP <= set(p):
                skipped["missing_bars"] += 1
                continue
            g = e1_gross(p)
            if g is None:
                continue
            if wd == 2:
                ev.setdefault(d, []).append(g - COST)
            else:
                ct.append(g - COST)
        vals = [x for v in ev.values() for x in v]
        n = len(vals)
        mean = statistics.mean(vals) if vals else float("nan")
        t = t_day(ev)
        cm = statistics.mean(ct) if ct else float("nan")
        ok = n >= N_MIN and mean > 0 and t >= T_MIN and mean > cm
        verdict = f"n={n} net={mean:+.1f} t_day={t:+.2f} ctl={cm:+.1f} (n={len(ct)}) {'PASS' if ok else 'FAIL'}"
        self.set_runtime_statistic("E1v", verdict)
        self.set_runtime_statistic("bar", f"n>={N_MIN} net>0 t_day>={T_MIN} beats control")
        self.set_runtime_statistic("skipped", ",".join(f"{k}={v}" for k, v in skipped.items()))
        self.log("E1v " + verdict)
