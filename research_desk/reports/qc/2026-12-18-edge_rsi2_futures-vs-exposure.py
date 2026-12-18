"""Pre-registered comparison (head of desk, 2026-12-18): RSI(2) index futures vs equal-weight
SPY/QQQ/IWM/DIA held at a constant 0.42x the account, rebalanced monthly. Edge only if the strategy
beats the benchmark on CAGR/maxDD AND on CAGR at matched max DD (benchmark scaled to 12% DD).

Data limit: the committed proxy table has ETF closes 2023-01..2025-06 only, so both legs are
computed on THAT window, on the same closes: the strategy replays QC's 166 round trips (dates and
ETFs from the orders file) at 0.75x equity per signal, entered and exited at the ETF close (QC used
15:45 futures prices; corr 0.992). The full 2022-12..2026-11 window needs the benchmark run on QC.
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/qc/2026-12-18-edge_rsi2_futures-vs-exposure.py"""
import numpy as np, pandas as pd
ETF = ('SPY', 'QQQ', 'IWM', 'DIA')
p = pd.read_csv('research_desk/data/daily_proxy_discovery.csv.gz', parse_dates=['date'], keep_default_na=False, na_values=[''])
C = pd.DataFrame({e: (lambda x: pd.Series(x.prev_c.shift(-1).to_numpy(), index=x.date))(p[p.symbol == e].sort_values('date')) for e in ETF}).dropna()
C = C[C.index >= '2023-01-01']
o = pd.read_csv('research_desk/reports/qc/2026-12-18-edge_rsi2_futures.orders.csv.gz')
o['d'] = pd.to_datetime(o.time).dt.tz_convert('America/New_York').dt.tz_localize(None).dt.normalize()
o['etf'] = o.symbol.str[:3].map({'MES': 'SPY', 'MNQ': 'QQQ', 'M2K': 'IWM', 'MYM': 'DIA'}); o['kind'] = o.tag.str.split().str[0]
tr = []
for sym, g in o.sort_values('id').groupby('symbol'):
    op = None
    for _, x in g.iterrows():
        if x.kind == 'entry': op = x
        elif op is not None: tr.append((op.etf, op.d, x.d)); op = None
T = pd.DataFrame(tr, columns=['etf', 'd0', 'd1'])
T = T[(T.d0 >= C.index[0]) & (T.d1 <= C.index[-1])]
def stats(eq):
    yrs = (eq.index[-1] - eq.index[0]).days / 365.25
    cagr = (eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1
    dd = (eq / eq.cummax() - 1).min()
    yr = eq.groupby(eq.index.year).last() / eq.groupby(eq.index.year).first().shift(0) - 1
    return cagr, dd, yr
# strategy: shares fixed at entry = 0.75 x equity / close
eq, cash_pnl, pos = [1.0], 0.0, {}
E = 1.0
for i in range(1, len(C)):
    d, prev = C.index[i], C.index[i - 1]
    E += sum(q * (C.at[d, e] - C.at[prev, e]) for e, q in pos.items())
    for e in [e for e in pos if ((T.etf == e) & (T.d1 == d)).any()]:
        del pos[e]
    for _, r in T[T.d0 == d].iterrows():
        pos[r.etf] = 0.75 * E / C.at[d, r.etf]
    eq.append(E)
S = pd.Series(eq, index=C.index)
def bench(L):
    E, sh, out = 1.0, None, []
    for i, d in enumerate(C.index):
        if sh is not None:
            E += sum(sh[e] * (C.at[d, e] - C.at[C.index[i - 1], e]) for e in ETF)
        if sh is None or d.month != C.index[i - 1].month:
            sh = {e: L * E / 4 / C.at[d, e] for e in ETF}
        out.append(E)
    return pd.Series(out, index=C.index)
B = bench(0.42)
cs, ds, ys = stats(S); cb, db, yb = stats(B)
print(f'window {C.index[0].date()}..{C.index[-1].date()} | trades replayed {len(T)}')
print(f'strategy  CAGR {cs:+.2%}  maxDD {ds:.2%}  CAGR/DD {cs / -ds:.2f}  years {dict((k, round(v * 100, 1)) for k, v in ys.items())}')
print(f'bench0.42 CAGR {cb:+.2%}  maxDD {db:.2%}  CAGR/DD {cb / -db:.2f}  years {dict((k, round(v * 100, 1)) for k, v in yb.items())}')
# matched DD: the strategy's QC max DD is 12%; also match the strategy's DD on this same window
for target in (0.12, -ds):
    lo, hi = 0.05, 5.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if -stats(bench(mid))[1] < target else (lo, mid)
    c2, d2, _ = stats(bench(lo))
    print(f'bench scaled to maxDD {target:.2%}: leverage {lo:.2f}x  CAGR {c2:+.2%}  (strategy {cs:+.2%})')
