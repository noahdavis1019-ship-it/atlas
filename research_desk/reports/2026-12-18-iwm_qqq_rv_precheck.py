"""Desk pre-check of idea A (pre-registered with the head of desk, 2026-12-18): IWM-QQQ relative
value, the rule exactly as registered, on proxy-table closes. Discovery only (2024-01..2025-06),
using 2023 rows only for warm-up.
Rule at the close: s = 5-day log return IWM - QQQ; z = (s - mean) / std over the PRIOR 120 sessions.
|z| >= 2: long the laggard, short the leader, legs sized to equal 20-day dollar volatility, gross 1.0x.
Exit when z crosses 0, or after 10 sessions. Cost: each leg's cost_bps (futures) per round trip.
Bar (same shape as QC, n >= 20): Sharpe >= 0.6, max DD <= 15%, each half positive, |beta to SPY| <= 0.2.
If negative, there is no QC run.
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/2026-12-18-iwm_qqq_rv_precheck.py"""
import numpy as np, pandas as pd
p = pd.read_csv('research_desk/data/daily_proxy_discovery.csv.gz', parse_dates=['date'], keep_default_na=False, na_values=[''])
C = pd.DataFrame({s: (lambda x: pd.Series(x.prev_c.shift(-1).to_numpy(), index=x.date))(p[p.symbol == s].sort_values('date'))
                  for s in ('IWM', 'QQQ', 'SPY')}).dropna()
cost = p.groupby('symbol').cost_bps.median()
r = C.pct_change()
s = np.log(C.IWM / C.IWM.shift(5)) - np.log(C.QQQ / C.QQQ.shift(5))
z = (s - s.rolling(120).mean().shift(1)) / s.rolling(120).std().shift(1)
vol = r.rolling(20).std()
pos = pd.DataFrame(0.0, index=C.index, columns=['IWM', 'QQQ'])  # weights held from this close to the next
trades, cur = [], None
for i, d in enumerate(C.index):
    if cur is not None:
        cur['age'] += 1
        if np.sign(z.iloc[i]) != cur['sign'] or cur['age'] >= 10 or np.isnan(z.iloc[i]):
            cur['d1'] = d; trades.append(cur); cur = None
    if cur is None and abs(z.iloc[i]) >= 2 and not np.isnan(vol.IWM.iloc[i]):
        sign = np.sign(z.iloc[i])  # z > 0: IWM led -> short IWM, long QQQ
        wi, wq = 1 / vol.IWM.iloc[i], 1 / vol.QQQ.iloc[i]; tot = wi + wq
        cur = dict(d0=d, sign=sign, age=0, w_iwm=-sign * wi / tot, w_qqq=sign * wq / tot)
    if cur is not None:
        pos.iloc[i] = [cur['w_iwm'], cur['w_qqq']]
pnl = (pos.shift(1) * r[['IWM', 'QQQ']]).sum(axis=1)
for t in trades:  # round-trip costs on both legs at exit
    pnl.loc[t['d1']] -= (abs(t['w_iwm']) * cost['IWM'] + abs(t['w_qqq']) * cost['QQQ']) / 1e4
disc = pnl[(pnl.index >= '2024-01-01') & (pnl.index <= '2025-06-30')]
T = [t for t in trades if pd.Timestamp('2024-01-01') <= t['d0'] <= pd.Timestamp('2025-06-30')]
eq = (1 + disc).cumprod(); dd = (eq / eq.cummax() - 1).min()
sh = disc.mean() / disc.std() * np.sqrt(252)
mid = disc.index[len(disc) // 2]
h1, h2 = (1 + disc[disc.index < mid]).prod() - 1, (1 + disc[disc.index >= mid]).prod() - 1
spy = r.SPY.reindex(disc.index); beta = disc.cov(spy) / spy.var()
ok = len(T) >= 20 and sh >= 0.6 and dd >= -0.15 and h1 > 0 and h2 > 0 and abs(beta) <= 0.2
print(f'discovery 2024-01..2025-06: round trips {len(T)}, total {eq.iloc[-1] - 1:+.2%}, Sharpe {sh:.2f}, maxDD {dd:.2%}, '
      f'halves {h1:+.2%}/{h2:+.2%}, beta {beta:+.2f} -> {"PASS" if ok else "FAIL"}')
tr = pd.DataFrame([dict(d0=t['d0'], d1=t['d1'], sign=t['sign'], ret=pnl.loc[t['d0']:t['d1']].iloc[1:].sum()) for t in T])
if len(tr):
    print(f"per trade: mean {tr.ret.mean() * 100:+.2f}%, hit {(tr.ret > 0).mean():.0%}, median hold {int((tr.d1 - tr.d0).dt.days.median())} days; "
          f"IWM-led (short IWM) n={int((tr.sign > 0).sum())} mean {tr[tr.sign > 0].ret.mean() * 100:+.2f}% | QQQ-led n={int((tr.sign < 0).sum())} mean {tr[tr.sign < 0].ret.mean() * 100:+.2f}%")
