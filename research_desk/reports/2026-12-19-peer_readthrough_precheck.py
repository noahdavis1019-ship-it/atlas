"""Desk pre-check of PC (pre-registered with the head of desk, approved 2026-12-19 19:11 UTC; this header
and bar committed before the first run). Earnings-season peer read-through, long.
Data: the every table (S&P 500, discovery 2024-01..2025-06), restricted to pre_tight == 1.
Bellwether: on a session, the name with the largest pre_mcap among the table's names sharing its 4-digit
SIC that day, when at least 3 other names share that SIC.
Trigger: the bellwether has earn_8k == 1 that session (results public before the open) and d0_ret >= +5%.
Trade: at that close, buy equal-weight the same-SIC peers that had NO earn_8k == 1 in their prior 60
sessions and none that day (peers yet to report this season; only past dates are used, no lookahead).
Hold 5 sessions (out_dclose_d5, gross), minus 10 bps per round trip.
Benchmark: the peers' sector ETF over the same 5 sessions (chained d0_sector_ret). Excess per event =
mean over peers of (out_dclose_d5 - 0.0010 - sector ETF return).
Bar: n >= 30 trigger events; mean excess per event > 0; t_day >= 1.5 (t of the mean, residuals clustered
by calendar week of the trigger); both halves (2024-01..09 and 2024-10..2025-06) positive.
Also listed, as asked by the head of desk: the bellwethers per SIC and how many events each supplies.
A fail is reported and the idea dropped; no tuning of +5%, 60 sessions or d5.
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/2026-12-19-peer_readthrough_precheck.py
RESULT (first run, 2026-12-19, after b886c40 committed this header): FAIL. 17 trigger events (32 peer
legs), mean excess +0.793% per event, t_day 0.66, hit 59%, halves +0.248%/+1.791%. n < 30 and t far
below 1.5; 13 bellwethers, none with more than 2 events. Dropped; +5% and 60 sessions not tuned."""
import numpy as np, pandas as pd

from research_desk import build

THRESH, LOOKBACK, COST = 0.05, 60, 0.0010
H1_END = pd.Timestamp('2024-09-30')
t = build.load_table(False, 'every')
t = t[t['pre_tight'] == 1].copy()
t['sic4'] = pd.to_numeric(t['sic'], errors='coerce')
t = t.dropna(subset=['sic4', 'pre_mcap']).sort_values(['symbol', 'date'])
# reported within the prior LOOKBACK sessions (exclusive of today): rolling max of the shifted flag
e = t['earn_8k'].fillna(0).astype(float)
t['rep_prior'] = (e.groupby(t['symbol']).transform(lambda s: s.shift(1).rolling(LOOKBACK, min_periods=1).max())
                  .fillna(0))
# sector ETF 5-session forward return from each date's close
sec = t.drop_duplicates(['sector', 'date']).pivot(index='date', columns='sector', values='d0_sector_ret').sort_index().fillna(0)
G = (1 + sec).cumprod()
fwd5 = (G.shift(-5) / G - 1)

events = []
for (d, sic), g in t.groupby(['date', 'sic4']):
    if len(g) < 4:
        continue
    bw = g.loc[g['pre_mcap'].idxmax()]
    if not (bw['earn_8k'] == 1 and bw['d0_ret'] >= THRESH):
        continue
    peers = g[(g['symbol'] != bw['symbol']) & (g['rep_prior'] == 0) & (g['earn_8k'].fillna(0) == 0)]
    peers = peers.dropna(subset=['out_dclose_d5'])
    if peers.empty:
        continue
    etf = peers['sector'].map(lambda s: fwd5.at[d, s] if s in fwd5.columns else np.nan)
    ex = (peers['out_dclose_d5'] - COST - etf).dropna()
    if ex.empty:
        continue
    events.append(dict(date=d, sic=int(sic), bellwether=bw['symbol'], bw_ret=bw['d0_ret'], peers=len(ex),
                       peer_names=','.join(peers.loc[ex.index, 'symbol']), excess=ex.mean(),
                       raw=(peers.loc[ex.index, 'out_dclose_d5'] - COST).mean()))
T = pd.DataFrame(events)
n = len(T)
if n == 0:
    print('trigger events 0 -> FAIL')
    raise SystemExit
x = T['excess']
wk = T['date'].dt.to_period('W')
res = (x - x.mean()).groupby(wk.to_numpy()).sum()
t_day = x.mean() / (np.sqrt((res ** 2).sum()) / n) if len(res) > 1 else float('nan')
h1, h2 = x[T['date'] <= H1_END].mean(), x[T['date'] > H1_END].mean()
ok = n >= 30 and x.mean() > 0 and t_day >= 1.5 and h1 > 0 and h2 > 0
print(f'trigger events {n} ({T.peers.sum()} peer legs), mean excess {x.mean() * 100:+.3f}% per event, '
      f't_day(week) {t_day:.2f}, hit {(x > 0).mean():.0%}, halves {h1 * 100:+.3f}%/{h2 * 100:+.3f}% | '
      f'raw net mean {T.raw.mean() * 100:+.3f}% -> {"PASS" if ok else "FAIL"}')
print('bellwethers per SIC (events, mean excess %):')
print(T.groupby(['sic', 'bellwether']).excess.agg(['count', lambda v: round(v.mean() * 100, 2)])
      .rename(columns={'<lambda_0>': 'mean_ex_pct'}).sort_values('count', ascending=False).to_string())
print(T.assign(bw_ret=(T.bw_ret * 100).round(1), excess=(T.excess * 100).round(2), raw=(T.raw * 100).round(2))
      .drop(columns='peer_names').to_string(index=False))
