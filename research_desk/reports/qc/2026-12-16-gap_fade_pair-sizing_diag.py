"""Discovery-only follow-up to the MOO QC run (2026-12-16): (a) sizing, (c) 2025 weakness.
QC liquid set: ADV >= $100M, prev_c >= $5, gap-up >= 3%; short at the open vs beta x SPY, 5 sessions.
Portfolio sim: slots of 1/(2N) equity per name held 5 sessions, candidates alphabetical
(QC coarse order), weekly P&L on equity. Vol-scaled: weight ~ median(atr)/atr, clipped [0.5, 2].
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/qc/2026-12-16-gap_fade_pair-sizing_diag.py"""
import numpy as np, pandas as pd
from research_desk import tree as T, config
rd = lambda p: pd.read_csv(p, keep_default_na=False, na_values=[''])
d = T.window(rd('research_desk/data/daily_discovery.csv.gz'), 'discovery'); d['date'] = pd.to_datetime(d['date'])
liq = d[(d.gap_dir > 0) & (d.gap_pct >= .03) & (d.pre_avgvol20 * d.prev_c >= 100e6) & (d.prev_c >= 5)].copy()
FEE20 = 15e-4  # measured in QC at $100k: $1.04/order (the $1 minimum), ~15 bps per pair at N=20;
# with the minimum binding, fee bps scale with N (smaller tickets)
liq['r0'] = -liq.xout_dopen_d5
liq = liq.dropna(subset=['r0'])
days = sorted(d.date.unique()); di = {x: i for i, x in enumerate(days)}; yrs = len(days) / 252
def sim(N, vol=False):
    taken, exits = [], []
    for day, g in liq.groupby('date'):
        i = di[day]; exits = [e for e in exits if e > i]; t = g.sort_values('symbol').iloc[:max(N - len(exits), 0)]
        taken += list(t.index); exits += [i + 5] * len(t)
    t = liq.loc[taken].copy(); t['r'] = t.r0 - FEE20 * N / 20
    w = (liq.pre_atr_pct.median() / t.pre_atr_pct).clip(.5, 2) if vol else 1.0
    t['pnl'] = t.r * w / (2 * N)
    wk = t.groupby(t.date.dt.to_period('W'))['pnl'].sum().reindex(pd.period_range(t.date.min(), t.date.max(), freq='W'), fill_value=0)
    eq = wk.cumsum(); dd = (eq - eq.cummax()).min()
    worst = t.pnl.min()
    return f"N={N}{' vol' if vol else ''}: trades {len(t)} ({len(t)/yrs:.0f}/yr) mean/trade {t.r.mean()*1e4:.1f}bps | on equity {wk.sum()/yrs*100:.1f}%/yr, weekly Sharpe(ann) {wk.mean()/wk.std()*np.sqrt(52):.2f}, maxDD {dd*100:.1f}%, worst trade {worst*100:.2f}% of equity"
print('(a) sizing at $100k, fee 15 bps x N/20')
for N, v in [(20, False), (20, True), (30, False), (30, True), (40, False)]:
    print(' ', sim(N, v))
print('(b) GC borrow 0.5%/yr over 7 calendar days =', round(0.005 * 7 / 365 * 1e4, 2), 'bps per trade')
print('(c) by quarter, net 10 bps, all liquid events')
liq['q'] = liq.date.dt.to_period('Q')
for q, g in liq.groupby('q'):
    s = T.rstats(g, 'against_gap', 'dopen', 'd5')
    print(f'  {q}: n={s["n"]} net {s["mean_bps"]} med {s["median_bps"]} t_day {s.get("t_day")} | unhedged short {-(g.out_dopen_d5.mean())*1e4-10:.1f}')
ex = T.ex_crash(liq); print('  ex-crash (no 2025-03/04):', T.rstats(ex, 'against_gap', 'dopen', 'd5')['mean_bps'])
