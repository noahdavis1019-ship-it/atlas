"""Audit of QC gap_fade_putspread_to orders (swing desk, 2026-12-18), as asked by the head of desk:
(1) P&L of clean spreads (combo in, combo out on day 5) vs the assignment / stray-stock path;
(2) why 98 early assignments; (3) traded vs all TO signals on the desk table.
Cash flows: options -q x price x 100; an assignment row closes the short put and delivers
+100 x q shares at the strike (cash -strike x 100 x q); stock orders -q x price. Fees excluded.
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/qc/2026-12-18-gap_fade_putspread_to-orders_audit.py"""
import numpy as np, pandas as pd
o = pd.read_csv('research_desk/reports/qc/2026-12-18-gap_fade_putspread_to.orders.csv.gz')
o['time'] = pd.to_datetime(o.time); o['et'] = o.time.dt.tz_convert('America/New_York')
o['tag'] = o.tag.fillna(''); o['opt'] = o.symbol.str.contains('P0')
o['und'] = o.symbol.str.split().str[0]
o['strike'] = np.where(o.opt, o.symbol.str[-8:].str.extract(r'(\d{8})')[0].astype(float) / 1000, np.nan)
o['exp'] = pd.to_datetime(o.symbol.str.extract(r'(\d{6})P\d{8}$')[0], format='%y%m%d', errors='coerce')
f = o[o.status == 3].copy()
# trades: each entry pair opens a trade; later rows on its contracts (or its stock) belong to it
f = f.sort_values('id')
trades, by_contract, by_und = [], {}, {}
for _, r in f.iterrows():
    if r.tag.startswith('bear put'):
        if r.quantity > 0:
            t = dict(und=r.und, d0=r.et, rows=[], path='clean'); trades.append(t)
        t = trades[-1]; t['rows'].append(r); by_contract[r.symbol] = t; by_und[r.und] = t
        continue
    t = by_contract.get(r.symbol) if r.opt else by_und.get(r.symbol)
    if t is None:
        continue
    t['rows'].append(r)
    if r.tag.startswith('Simulated'):
        t['path'] = 'assigned'; t['assign_et'] = r.et; t['k_short'] = r.strike; t['exp'] = r.exp; t['q'] = r.quantity
    elif r.tag.startswith(('stray', 'exit: stray')) and t['path'] == 'clean':
        t['path'] = 'stray'
    elif r.tag == '' and t['path'] == 'clean':
        t['path'] = 'expired'
def pnl(t):
    cash = 0.0
    for r in t['rows']:
        if r.tag.startswith('Simulated'):
            cash += -r.strike * 100 * r.quantity  # shares delivered at the strike (long q*100)
        elif r.opt:
            cash += -r.quantity * r.price * 100
        else:
            cash += -r.quantity * r.price
    return cash
T = pd.DataFrame([dict(und=t['und'], d0=t['d0'], path=t['path'], pnl=pnl(t),
                       debit=sum(-r.quantity * r.price * 100 for r in t['rows'] if r.tag.startswith('bear put')),
                       assign_et=t.get('assign_et'), exp=t.get('exp')) for t in trades])
T['ret_on_debit'] = T.pnl / -T.debit
print('trades', len(T), T.path.value_counts().to_dict())
g = T.groupby('path').agg(n=('pnl', 'size'), pnl_sum=('pnl', 'sum'), pnl_mean=('pnl', 'mean'), ret_on_debit=('ret_on_debit', 'mean'))
print(g.round(2).to_string())
c = T[T.path == 'clean']
print(f"clean spreads: mean P&L ${c.pnl.mean():.0f}, mean return on debit {c.ret_on_debit.mean():+.1%}, win rate {(c.pnl > 0).mean():.0%}, by year",
      c.groupby(c.d0.dt.year).ret_on_debit.mean().round(3).to_dict())
# (2) assignments: when, how close to expiry, and what the other leg was sold for
a = f[f.tag.str.startswith('Simulated')].copy()
a['hour_et'] = a.et.dt.strftime('%H:%M'); a['dte'] = (a.exp - a.et.dt.tz_localize(None).dt.normalize()).dt.days
fl = f[f.tag.str.startswith('assigned: flatten other')]
print('assignments', len(a), '| ET time of the assignment rows', a.hour_et.value_counts().head(5).to_dict(),
      '| days to expiry: median', int(a.dte.median()), 'min', int(a.dte.min()), 'max', int(a.dte.max()))
st = f[f.tag.str.startswith(('stray', 'exit: stray'))]
print('protective (long) put sold at flatten: median price', fl.price.median(), '| share sold at <= $0.10:', round((fl.price <= 0.10).mean(), 2),
      '| flatten fills ET', pd.to_datetime(fl.time).dt.tz_convert('America/New_York').dt.strftime('%H:%M').value_counts().head(3).to_dict())
m = a.merge(st[['und', 'price', 'et']].rename(columns={'price': 'stock_px', 'et': 'sold_et'}), on='und')
m = m[m.sold_et >= m.et].sort_values('sold_et').drop_duplicates('id')
m['itm_pct'] = m.strike / m.stock_px - 1
print('short put moneyness at assignment (strike / stock sale price - 1): median', f"{m.itm_pct.median():+.1%}", '| stock sold same day:',
      round((m.sold_et.dt.date == m.et.dt.date).mean(), 2), '| stock sale times', m.sold_et.dt.strftime('%H:%M').value_counts().head(3).to_dict())
# (3) traded subset vs all TO gap-ups on the desk table (unhedged, dopen d5, 2023-01..2025-06)
from research_desk.build import load_table
from research_desk import tree as Tr
b = load_table(False, 'bias'); up = b[(b.gap_dir > 0) & (b.pre_avgvol20 * b.prev_c >= 100e6) & (b.prev_c >= 10) & (b.pre_turnover20 >= 0.02285)]
up = up.assign(d=pd.to_datetime(up.date).dt.normalize())
keys = set(zip(T.und, T.d0.dt.tz_localize(None).dt.normalize()))
up['traded'] = [(s, d) in keys for s, d in zip(up.symbol, up.d)]
for k, x in up.groupby('traded'):
    s = Tr.rstats(x, 'against_gap', 'dopen', 'd5', adjusted=False)
    print(f"desk table TO liquid ($10+), traded={k}: n={s['n']} unhedged fade {s['mean_bps']} bps (t_day {s['t_day']})")
