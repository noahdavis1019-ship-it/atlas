"""Swing/macro desk first look at the futures-proxy table (discovery only, 2026-12-17).
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/2026-12-17-proxy_first_look.py"""
import pandas as pd
from research_desk import tree as T
d = T.window(pd.read_csv('research_desk/data/daily_proxy_discovery.csv.gz', keep_default_na=False, na_values=['']), 'discovery')
f = lambda x, *a: (lambda s, e: f"n={s['n']} {s.get('mean_bps')} t_day {s.get('t_day')} | exc {e.get('mean_bps')} {e.get('t_day')}")(T.rstats(x, *a), T.rstats(T.ex_crash(x), *a))
print('rows', len(d), d.pre_gap_atr.quantile([.5,.75,.9]).round(2).to_dict())
print('-- eod gap fade (against_gap, dopen->eod)')
for g in ['index','metal','energy','rates']:
    x = d[d.pre_group == g]
    print(g, 'all', f(x, 'against_gap', 'dopen', 'eod'), '|| gap_atr>=0.3', f(x[x.pre_gap_atr >= 0.3], 'against_gap', 'dopen', 'eod'))
print('-- trend: long if pre_ret20>0 / short if <0, dclose d20 and d5')
for g in ['index','metal','energy','rates']:
    x = d[d.pre_group == g]
    for h in ['d5','d20']:
        print(g, h, 'long up', f(x[x.pre_ret20 > 0], 'long', 'dclose', h), '|| short down', f(x[x.pre_ret20 < 0], 'short', 'dclose', h))
print('-- unconditional long, and metal eod by gap direction')
for g in ['index','metal','energy','rates']:
    x = d[d.pre_group == g]
    print(g, 'long eod', f(x, 'long', 'dopen', 'eod'), '| long d5', f(x, 'long', 'dclose', 'd5'), '| long d20', f(x, 'long', 'dclose', 'd20'))
x = d[d.pre_group == 'metal']
for nm, y in [('gap up', x[x.gap_dir > 0]), ('gap down', x[x.gap_dir < 0])]:
    print('metal', nm, 'with_gap eod', f(y, 'with_gap', 'dopen', 'eod'))
for s in ['GLD','SLV']:
    y = d[d.symbol == s]; print(s, 'with_gap eod', f(y, 'with_gap', 'dopen', 'eod'), '| with_gap eod gap_atr>=0.3', f(y[y.pre_gap_atr>=0.3], 'with_gap', 'dopen', 'eod'))
print('cost_bps', d.groupby('symbol').cost_bps.median().round(2).to_dict())
print('-- d2/d5 after big gaps (pre_gap_atr >= 0.5), with_gap, and long-drift for comparison')
for g in ['index','metal','energy','rates']:
    x = d[(d.pre_group == g) & (d.pre_gap_atr >= 0.5)]
    for h in ['d2','d5']:
        print(g, h, 'with_gap', f(x, 'with_gap', 'dclose', h))
