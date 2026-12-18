"""Audit of QC edge_rsi2_metals orders against the GLD/SLV proxy rows (swing desk, 2026-12-18).
For each futures round trip: did the same-day GLD/SLV close have RSI(2) < 10 above its 200-day
(the desk rule)? And how does the futures trade return compare with the ETF's return over the
same dates? Proxy closes are rebuilt from the committed table (prev_c of the next row); they
cover 2023-01..2025-06, so later trades have no ETF comparison.
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/qc/2026-12-18-edge_rsi2_metals-orders_audit.py"""
import pandas as pd, numpy as np
from research_desk import proxy
o = pd.read_csv('research_desk/reports/qc/2026-12-18-edge_rsi2_metals.orders.csv.gz')
o['time'] = pd.to_datetime(o.time); o['et'] = o.time.dt.tz_convert('America/New_York')
o['root'] = o.symbol.str.extract(r'^([A-Z]+?)\d')[0].str.replace('MGC', 'MGC').str[:3]
o['etf'] = np.where(o.symbol.str.startswith('MGC'), 'GLD', 'SLV')
o['kind'] = o.tag.fillna('').str.split().str[0]
print('status', o.status.value_counts().to_dict(), '| kinds', o.kind.value_counts().to_dict())
print('order times ET:', o.et.dt.strftime('%H:%M').value_counts().head(4).to_dict())
p = pd.read_csv('research_desk/data/daily_proxy_discovery.csv.gz', parse_dates=['date'], keep_default_na=False, na_values=[''])
cl = {}
for s in ('GLD', 'SLV'):
    x = p[p.symbol == s].sort_values('date'); c = pd.Series(x.prev_c.shift(-1).to_numpy(), index=x.date)
    dc = proxy._dip_cols(c.reset_index(drop=True)); dc.index = c.index; cl[s] = (c, dc)
# pair entries with the next exit/roll-out/liquidate of the same contract
trades = []
for sym, g in o[o.status == 3].sort_values('id').groupby('symbol'):
    op = None
    for _, r in g.iterrows():
        if r.kind == 'entry' or (r.kind == 'roll' and r.quantity > 0):
            op = r
        elif op is not None:
            trades.append(dict(etf=op.etf, sym=sym, d0=op.et.normalize().tz_localize(None), d1=r.et.normalize().tz_localize(None),
                               p0=op.price, p1=r.price, how=r.kind)); op = None
t = pd.DataFrame(trades); t['fut_ret'] = t.p1 / t.p0 - 1
def etf(row, f):
    c, dc = cl[row.etf]
    return f(c, dc, row)
t['etf_ret'] = t.apply(lambda r: etf(r, lambda c, dc, r: c.get(r.d1, np.nan) / c.get(r.d0, np.nan) - 1), axis=1)
t['etf_rsi2'] = t.apply(lambda r: etf(r, lambda c, dc, r: dc['rsi2'].get(r.d0, np.nan)), axis=1)
t['etf_up200'] = t.apply(lambda r: etf(r, lambda c, dc, r: dc['above_sma200'].get(r.d0, np.nan)), axis=1)
t['yr'] = t.d0.dt.year
print('round trips', len(t), 'by exit kind', t.how.value_counts().to_dict())
print('futures return per trade, mean %', round(t.fut_ret.mean() * 100, 2), 'by year', (t.groupby('yr').fut_ret.mean() * 100).round(2).to_dict())
m = t.dropna(subset=['etf_ret'])
print('trades with an ETF comparison', len(m), '| corr(fut, etf)', round(m.fut_ret.corr(m.etf_ret), 3),
      '| mean fut %', round(m.fut_ret.mean() * 100, 2), 'mean etf %', round(m.etf_ret.mean() * 100, 2))
print('same-day ETF rule fired (RSI2<10 & above 200d):', int(((m.etf_rsi2 < 10) & (m.etf_up200 == 1)).sum()), 'of', len(m),
      '| ETF RSI2 median on entry days', round(m.etf_rsi2.median(), 1))
m['gap'] = (m.fut_ret - m.etf_ret) * 100
print('largest futures-vs-ETF gaps (pct points):'); print(m.reindex(m.gap.abs().sort_values(ascending=False).index).head(8)[
    ['sym', 'd0', 'd1', 'how', 'p0', 'p1', 'fut_ret', 'etf_ret', 'etf_rsi2']].to_string())
print('holding days: median', int((t.d1 - t.d0).dt.days.median()), 'max', int((t.d1 - t.d0).dt.days.max()))
# contracts near delivery: days from exit to the first day of the contract month (negative = inside it)
MON = dict(zip('FGHJKMNQUVXZ', range(1, 13)))
cm = t.sym.str.extract(r'([FGHJKMNQUVXZ])(\d\d)$')
t['cmonth'] = pd.to_datetime(dict(year=2000 + cm[1].astype(int), month=cm[0].map(MON), day=1))
t['days_to_cmonth'] = (t.cmonth - t.d1).dt.days
near = t.days_to_cmonth <= 7
print('trades exiting within 7 days of (or inside) the contract month:', int(near.sum()), 'of', len(t),
      '| mean %', round(t[near].fut_ret.mean() * 100, 2), '| rest mean %', round(t[~near].fut_ret.mean() * 100, 2),
      '| share of total loss', round(t[near].fut_ret.sum() / t.fut_ret.sum(), 2))
mm = t[~near].dropna(subset=['etf_ret'])
print('away from delivery, with ETF comparison:', len(mm), 'fut %', round(mm.fut_ret.mean() * 100, 2), 'etf %', round(mm.etf_ret.mean() * 100, 2),
      'corr', round(mm.fut_ret.corr(mm.etf_ret), 3))
print('by root:', t.assign(root=t.sym.str[:3]).groupby(['root', near.rename('near')]).fut_ret.agg(['count', 'mean']).round(4).to_dict('index'))
