"""Discovery-only tests for the coordinator's QC follow-up (2026-12-16):
(1) entry: signal from the premarket gap (pre_pm_ret, last premarket minute) instead of the open,
(3) tails: gap-size cap, and a close-checked stop (exit at the first of the eod/d1/d2 closes
    that is >= STOP against; the table has no closes for d3/d4 and no intraday highs).
QC's liquid set: 20-day ADV >= $100M (pre_avgvol20 x prev_c), prev_c >= $5, gap-up >= 3%.
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/qc/2026-12-16-gap_fade_pair-tail_entry_diag.py"""
import numpy as np, pandas as pd
from research_desk import tree as T, config
rd = lambda p: pd.read_csv(p, keep_default_na=False, na_values=[''])
d = T.window(rd('research_desk/data/daily_discovery.csv.gz'), 'discovery')
up = d[(d.gap_dir > 0) & (d.gap_pct >= 0.03)].copy()
liq = up[(up.pre_avgvol20 * up.prev_c >= 100e6) & (up.prev_c >= 5)].copy()
C = config.COST_BPS / 1e4
def st(x, r):
    s = T.stats(r, pd.to_datetime(x.loc[r.index, 'date']).dt.to_period('W').dt.start_time)
    return f"n={s['n']} net {s['mean_bps']} med {s['median_bps']} t_day {s['t_day']} p1 {round(r.quantile(.01)*1e4)} min {round(r.min()*1e4)}"
base = -liq.xout_dopen_d5 - C
print('base liquid', st(liq, base))
print('-- gap-size bins (short, net bps)')
for lo, hi in [(.03, .05), (.05, .10), (.10, .15), (.15, .25), (.25, 9)]:
    m = (liq.gap_pct >= lo) & (liq.gap_pct < hi); print(f'  gap {lo:.2f}-{hi:.2f}', st(liq[m], base[m]))
for cap in [.10, .15, .20]:
    m = liq.gap_pct < cap; print(f'cap gap<{cap:.2f}', st(liq[m], base[m]), f'| dropped n={(~m).sum()} net {round(base[~m].mean()*1e4,1)}')
print('-- close-checked stop: cover at first of eod/d1/d2 close where the stock is up >= STOP from entry (raw)')
for stop in [.10, .15, .20, .30]:
    r = base.copy(); hit = pd.Series(False, index=liq.index)
    for h in ['eod', 'd1', 'd2']:
        trig = (~hit) & (liq[f'out_dopen_{h}'] >= stop)
        r[trig] = -liq.loc[trig, f'xout_dopen_{h}'] - C; hit |= trig
    print(f'  stop {stop:.2f}: stopped {int(hit.sum())}', st(liq, r))
print('-- (1) premarket signal (minute table, same names; pre_pm_ret = last premarket price / prev close - 1)')
mt = T.window(rd('research_desk/data/features_discovery.csv.gz'), 'discovery')
mu = mt[(mt.gap_dir > 0) & (mt.gap_pct >= 0.03) & (mt.prev_c >= 5) & (mt.pre_avgvol20 * mt.prev_c >= 100e6)].copy()
r = -mu.xout_open_d5 - C
print('  open-gap set', st(mu, r.dropna()), 'pm available', int(mu.pre_pm_ret.notna().sum()))
for th in [.02, .03]:
    m = mu.pre_pm_ret >= th
    print(f'  pm>={th:.2f} (of the open-gap set)', st(mu[m], r[m].dropna()), f'| missed (pm<{th:.2f}) n={int((~m).sum())} net {round(r[~m].mean()*1e4,1)}')
