"""Swing desk pre-screen of the RSI(2) dip family on the futures-proxy discovery table,
2026-12-18, before the nightly adds the columns. Closes are rebuilt from the table itself:
a row's prev_c is the previous session's close. The 200-day average needs 200 sessions of
history; the committed file starts 2023-01-04 (warm-up rows included), so the averages are built
on all rows and only then cut to the discovery window. (First version, 942e9d9, cut first and
lost the 200-day until 2024-10: corrected 2026-12-18.)
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/2026-12-18-rsi2_proxy_prescreen.py"""
import pandas as pd
from research_desk import proxy, tree as T
d = pd.read_csv('research_desk/data/daily_proxy_discovery.csv.gz', keep_default_na=False, na_values=[''],
                parse_dates=['date']).sort_values(['symbol', 'date'])  # from 2023-01: warm-up rows included
rows = []
for s, x in d.groupby('symbol'):
    x = x.copy(); c = x['prev_c'].shift(-1)  # this session's close = next row's prior close
    dc = proxy._dip_cols(c.reset_index(drop=True)); dc.index = x.index
    rows.append(pd.concat([x, dc.add_prefix('x_')], axis=1))
d = T.window(pd.concat(rows), 'discovery')  # window AFTER the averages are built
spy = d[d.symbol == 'SPY'].set_index('date')['x_above_sma200']
d['x_spy_up'] = d['date'].map(spy)
def show(tag, x, side='long', h='d5'):
    s = T.rstats(x, side, 'dclose', h); e = T.rstats(T.ex_crash(x), side, 'dclose', h)
    print(f"{tag:60s} n={s['n']:4d} {s.get('mean_bps', float('nan')):7.1f} t_day {s.get('t_day', float('nan')):5.2f} hit {s.get('hit', float('nan'))} | exc {e.get('mean_bps', float('nan')):7.1f} {e.get('t_day', float('nan')):5.2f}")
ix = d[d.pre_group == 'index']; tr = ix[ix.x_above_sma200 == 1]
for h in ['d1', 'd2', 'd5']:
    show(f'index long all, {h} (drift base)', ix, h=h)
    show(f'index RSI2<10 above 200d, {h} (the QC rule)', tr[tr.x_rsi2 < 10], h=h)
show('index RSI2<10, no trend filter, d5', ix[ix.x_rsi2 < 10])
show('index RSI2<5 above 200d, d5', tr[tr.x_rsi2 < 5])
show('index RSI2 5-10 above 200d, d5', tr[(tr.x_rsi2 >= 5) & (tr.x_rsi2 < 10)])
show('index RSI2<10 above 200d & 3+ down closes, d5', tr[(tr.x_rsi2 < 10) & (tr.x_down_streak >= 3)])
show('index RSI2<10 above 200d & ATR top half, d5', tr[(tr.x_rsi2 < 10) & (tr.pre_atr_pct >= ix.pre_atr_pct.median())])
show('index RSI2<10 above 200d, Mon/Tue entries, d5', tr[(tr.x_rsi2 < 10) & tr.pre_dow.isin([0, 1])])
for g in ['metal', 'rates', 'energy']:
    y = d[(d.pre_group == g) & (d.x_above_sma200 == 1)]
    show(f'{g} RSI2<10 above own 200d, d5', y[y.x_rsi2 < 10])
gl = d[d.pre_group.isin(['metal', 'rates'])]
show('metal+rates RSI2<10 while SPY above 200d, d5', gl[(gl.x_rsi2 < 10) & (gl.x_spy_up == 1)])
bear = ix[ix.x_above_sma200 == 0]
show('index SHORT: RSI2>90 below 200d, d5', bear[bear.x_rsi2 > 90], side='short')
show('index SHORT: RSI2>90 below 200d, d2', bear[bear.x_rsi2 > 90], side='short', h='d2')
