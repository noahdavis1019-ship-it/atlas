"""Audit of QC gap_fade_call_credit orders (swing desk, 2026-12-18, at the head of desk's request).
Checks leg pairing and order status, assignments, stray stock, the 1% sizing, and option cash
flow by year. Run: .venv/bin/python research_desk/reports/qc/2026-12-18-gap_fade_call_credit-orders_audit.py"""
import pandas as pd
o = pd.read_csv('research_desk/reports/qc/2026-12-18-gap_fade_call_credit.orders.csv.gz')
o['kind'] = o.tag.fillna('').str.split().str[0]; o['und'] = o.symbol.str.split().str[0]
o['yr'] = pd.to_datetime(o.time).dt.year; o['opt'] = o.symbol.str.contains(' ')
print('status (3 filled, 7 invalid) by kind'); print(pd.crosstab(o.kind, o.status))
en = o[o.kind.isin(['long', 'short'])]
print('entry pairs (long status, short status)'); print(en.pivot_table(index=['time', 'und'], columns='kind', values='status', aggfunc='first').value_counts().to_string())
inv = o[(o.kind == 'exit') & (o.status == 7)]
print('invalid exits: selling a long call', int((inv.quantity < 0).sum()), '| buying back a short call', int((inv.quantity > 0).sum()))
a = o[(o.kind == 'Simulated') & (o.status == 3)]
print('assignments (all short legs):', len(a), bool((a.quantity > 0).all()), a.yr.value_counts().sort_index().to_dict())
st = o[~o.opt & (o.status == 3)]
pos = (-100 * a.groupby('und').quantity.sum()).add(st.groupby('symbol').quantity.sum(), fill_value=0)
print('names left with stock after assignment + margin calls:', int((pos != 0).sum()), 'net shares', int(pos.sum()))
print('margin-call orders by year', o[o.kind == 'Margin'].yr.value_counts().sort_index().to_dict())
f = o[(o.status == 3) & o.opt & (o.kind != 'Simulated')]
print('filled option cash flow by year $', (-f.quantity * f.price * 100).groupby(f.yr).sum().round(0).to_dict())
s = f[f.kind == 'short'].copy(); s['credit'] = s.tag.str.extract(r'credit=([\d.]+)')[0].astype(float); s['ks'] = s.symbol.str[-8:].astype(float) / 1000
l = f[f.kind == 'long'].copy(); l['kl'] = l.symbol.str[-8:].astype(float) / 1000
m = s.merge(l[['time', 'und', 'kl']], on=['time', 'und']); m['risk'] = (m.kl - m.ks - m.credit) * 100 * (-m.quantity)
print('risk $ per filled spread by year: median / max', m.groupby('yr').risk.agg(['median', 'max']).round(0).to_dict('index'))
