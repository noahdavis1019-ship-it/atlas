"""Grade of QC edge_rsi2_futures v2 (swing desk, 2026-12-18): bar, guard stats, entry dates vs
the ETF rule on the proxy table, and what flatters it (year concentration, drift, leverage).
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/qc/2026-12-18-edge_rsi2_futures-v2_grade.py"""
import json, numpy as np, pandas as pd
from research_desk import proxy
J = json.load(open('research_desk/reports/qc/2026-12-18-edge_rsi2_futures.json'))
r = J['runtime_statistics']; s = J['statistics']
y = {k: float(v.strip('%')) / 100 for k, v in r.items() if k.startswith('Y')}
h1 = (1 + y['Y2023']) * (1 + y['Y2024']) - 1; h2 = (1 + y['Y2025']) * (1 + y['Y2026']) - 1
print('BAR: CAGR', s['Compounding Annual Return'], '(>=10%) | DD', s['Drawdown'], '(<=20%) | half 2023-24', f'{h1:+.1%}', '| half 2025-26', f'{h2:+.1%}')
print('guards', {k: r[k] for k in ('Rolls', 'RollFails', 'NoTarget', 'SameDayBars')})
o = pd.read_csv('research_desk/reports/qc/2026-12-18-edge_rsi2_futures.orders.csv.gz')
o['et'] = pd.to_datetime(o.time).dt.tz_convert('America/New_York'); o['kind'] = o.tag.fillna('').str.split().str[0]
o['etf'] = o.symbol.str[:3].map({'MES': 'SPY', 'MNQ': 'QQQ', 'M2K': 'IWM', 'MYM': 'DIA'})
print('orders', len(o), 'status', o.status.value_counts().to_dict(), 'kinds', o.kind.value_counts().to_dict(),
      'times', o.et.dt.strftime('%H:%M').value_counts().to_dict())
tr = []
for sym, g in o[o.status == 3].sort_values('id').groupby('symbol'):
    op = None
    for _, x in g.iterrows():
        if x.kind == 'entry': op = x
        elif op is not None:
            tr.append(dict(etf=op.etf, sym=sym, d0=op.et.tz_localize(None).normalize(), d1=x.et.tz_localize(None).normalize(),
                           ret=(x.price / op.price - 1) * np.sign(op.quantity), q=op.quantity, px=op.price)); op = None
t = pd.DataFrame(tr); t['yr'] = t.d0.dt.year
print('round trips', len(t), '| mean %', round(t.ret.mean() * 100, 3), '| hit', round((t.ret > 0).mean(), 3))
print('by year: n / mean % / sum %', t.groupby('yr').ret.agg(['count', 'mean', 'sum']).mul([1, 100, 100]).round(2).to_dict('index'))
p = pd.read_csv('research_desk/data/daily_proxy_discovery.csv.gz', parse_dates=['date'], keep_default_na=False, na_values=[''])
chk, drift = [], []
for e in ('SPY', 'QQQ', 'IWM', 'DIA'):
    x = p[p.symbol == e].sort_values('date'); c = pd.Series(x.prev_c.shift(-1).to_numpy(), index=x.date).dropna()
    dc = proxy._dip_cols(c.reset_index(drop=True)); dc.index = c.index
    rule = (dc.rsi2 < 10) & (dc.above_sma200 == 1)
    te = t[t.etf == e]
    for _, x2 in te.iterrows():
        if x2.d0 in c.index and x2.d1 in c.index:
            chk.append(dict(etf=e, d0=x2.d0, rule=bool(rule.get(x2.d0, False)), rsi=dc.rsi2.get(x2.d0), fut=x2.ret, etfret=c[x2.d1] / c[x2.d0] - 1,
                            hold=int((c.index.get_loc(x2.d1) - c.index.get_loc(x2.d0)))))
    fires = rule[rule & (rule.index >= '2023-01-01')]
    covered = fires.index[fires.index <= c.index.max() - pd.Timedelta(days=20)]
    taken = set(te.d0)
    drift.append(dict(etf=e, rule_days=len(covered), taken=len([d for d in covered if d in taken]),
                      mean_5d_all=round(float((c.shift(-5) / c - 1).mean() * 100), 3)))
k = pd.DataFrame(chk)
print('entries checkable on the proxy table (2023-01..2025-06):', len(k), '| ETF rule true at the close on', int(k.rule.sum()),
      '| RSI2 at close median', round(k.rsi.median(), 1), '| max', round(k.rsi.max(), 1))
print('futures vs ETF over the same dates: corr', round(k.fut.corr(k.etfret), 3), 'mean fut %', round(k.fut.mean() * 100, 3), 'mean etf %', round(k.etfret.mean() * 100, 3),
      '| median hold sessions', int(k.hold.median()))
print('rule days vs entries taken (rule at the 16:00 close; QC decides at 15:45):', drift)
print('per-trade mean vs a random 5-session hold (drift): see mean_5d_all above')
top = t.ret.sort_values(ascending=False); print('top 5 trades share of summed return', round(top.head(5).sum() / t.ret.sum(), 3))
print('2026 share of summed return', round(t[t.yr == 2026].ret.sum() / t.ret.sum(), 3))
lev = (t.q.abs() * t.px).groupby(t.d0).sum()
print('beta', s['Beta'], '| sizing: 0.75x account per signal; same-day signals stack (max signals in one day:', int(t.groupby('d0').size().max()), ')')
# exposure-matched comparison: the same average notional held in the index every day
t['sess'] = [np.busday_count(a.date(), b.date()) for a, b in zip(t.d0, t.d1)]
days = np.busday_count(pd.Timestamp('2022-12-01').date(), pd.Timestamp('2026-11-30').date())
expo = (t.sess * 0.75).sum() / days
print('mean hold sessions', round(t.sess.mean(), 2), '| average exposure (x account)', round(expo, 3))
for e in ('SPY', 'QQQ'):
    x = p[p.symbol == e].sort_values('date'); c = pd.Series(x.prev_c.shift(-1).to_numpy(), index=x.date).dropna()
    c = c[c.index >= '2023-01-01']; yrs = len(c) / 252
    print(f'{e} buy-and-hold 2023-01..2025-06: {((c.iloc[-1] / c.iloc[0]) ** (1 / yrs) - 1):+.1%}/yr; at the strategy exposure ~{expo * ((c.iloc[-1] / c.iloc[0]) ** (1 / yrs) - 1):+.1%}/yr')
per_sess = {e: float((pd.Series(p[p.symbol == e].sort_values('date').prev_c.shift(-1).to_numpy()).pct_change().mean())) for e in ('SPY', 'QQQ', 'IWM', 'DIA')}
k['drift_same_len'] = k.apply(lambda z: per_sess[z.etf] * z.hold, axis=1)
print('checkable trades: ETF return', round(k.etfret.mean() * 100, 3), '% vs drift for the same hold length', round(k.drift_same_len.mean() * 100, 3), '%')
