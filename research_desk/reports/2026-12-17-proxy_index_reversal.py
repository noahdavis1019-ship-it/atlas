"""Swing/macro desk, 2026-12-17 22:11 cycle: index proxies, long after a weak week or a vol spike vs long-all (discovery only).
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/2026-12-17-proxy_index_reversal.py"""
import pandas as pd
from research_desk import tree as T
d = T.window(pd.read_csv('research_desk/data/daily_proxy_discovery.csv.gz', keep_default_na=False, na_values=['']), 'discovery')
f = lambda x, *a: (lambda s, e: f"n={s['n']} {s.get('mean_bps')} t_day {s.get('t_day')} | exc {e.get('mean_bps')} {e.get('t_day')}")(T.rstats(x, *a), T.rstats(T.ex_crash(x), *a))
x = d[d.pre_group == 'index']
print('rv5/rv20 q', x.pre_rv5_vs_rv20.quantile([.5, .8]).round(2).to_dict(), 'ret5 q20', round(x.pre_ret5.quantile(.2), 4))
for h in ['d2', 'd5']:
    print(h, 'long all', f(x, 'long', 'dclose', h))
    print(h, 'long ret5 bottom quintile', f(x[x.pre_ret5 <= x.pre_ret5.quantile(.2)], 'long', 'dclose', h))
    print(h, 'long rv5/rv20 top quintile', f(x[x.pre_rv5_vs_rv20 >= x.pre_rv5_vs_rv20.quantile(.8)], 'long', 'dclose', h))
