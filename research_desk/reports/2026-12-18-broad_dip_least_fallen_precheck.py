"""Desk pre-check of PR-2 (pre-registered with the head of desk, approved 2026-12-18 10:15 UTC, header
committed before the first run). Broad dip, buy the least-fallen index. Discovery only (2024-01..2025-06);
2023 rows are warm-up only. Proxy-table closes for SPY/QQQ/IWM/DIA stand in for ES/NQ/YM/RTY.
Rule at the close of day d: if all four 3-session returns (close d / close d-3 - 1) are <= -3% (X fixed in
advance, not to be tuned), buy the one with the highest 3-session return (fell least). Exit at a close when
that ETF's close is above its own 5-day average (today included), or after 10 sessions: the same exit as
the v2 RSI(2) rule, so only the entry differs. One position at a time; a signal while holding is skipped.
Cost: that symbol's median cost_bps (futures) per round trip.
Comparison: an equal-weight basket of all four, bought and sold on the same days, same cost.
Bar: n >= 20 signals; mean per trade > 0 net; t_day >= 1.5 (t clustered by calendar week of entry);
the pick beats the same-day basket by >= 0.20% mean per trade. A fail is reported and the idea dropped.
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/2026-12-18-broad_dip_least_fallen_precheck.py
RESULT (first run, 2026-12-18, after 6d08563 committed this header): FAIL. 3 signals (2024-08-05,
2024-12-19, 2025-04-03), all picks DIA, mean +1.073%, pick - basket -0.633%. n < 20 and the pick lags the
basket: in a broad dip the least-fallen index rebounds least. Dropped; X not tuned, no QC run."""
import numpy as np, pandas as pd

X, LOOK, EXIT_SMA, MAX_HOLD = -0.03, 3, 5, 10
SYMS = ('SPY', 'QQQ', 'IWM', 'DIA')
p = pd.read_csv('research_desk/data/daily_proxy_discovery.csv.gz', parse_dates=['date'], keep_default_na=False, na_values=[''])
C = pd.DataFrame({s: (lambda x: pd.Series(x.prev_c.shift(-1).to_numpy(), index=x.date))(p[p.symbol == s].sort_values('date'))
                  for s in SYMS}).dropna()
cost = p.groupby('symbol').cost_bps.median()
r3 = C / C.shift(LOOK) - 1
sma = C.rolling(EXIT_SMA).mean()
idx = list(C.index)
trades, i = [], 0
while i < len(idx):
    d = idx[i]
    row = r3.loc[d]
    if row.notna().all() and (row <= X).all():
        pick = row.idxmax()
        j = i
        while True:
            j += 1
            if j >= len(idx):
                break
            if C[pick].iloc[j] > sma[pick].iloc[j] or j - i >= MAX_HOLD:
                break
        if j >= len(idx):
            break
        d1 = idx[j]
        ret = C[pick].iloc[j] / C[pick].iloc[i] - 1 - cost[pick] / 1e4
        bask = np.mean([C[s].iloc[j] / C[s].iloc[i] - 1 - cost[s] / 1e4 for s in SYMS])
        trades.append(dict(d0=d, d1=d1, pick=pick, hold=j - i, ret=ret, basket=bask))
        i = j + 1
        continue
    i += 1
T = pd.DataFrame(trades)
T = T[(T.d0 >= '2024-01-01') & (T.d0 <= '2025-06-30')]


def t_week(x, dates):
    # cluster-robust t of the mean: residuals summed within each calendar week of entry
    e = pd.Series((x - x.mean()).to_numpy(), index=dates.dt.to_period('W').to_numpy())
    g = e.groupby(level=0).sum()
    if len(x) < 2 or len(g) < 2:
        return float('nan')
    return x.mean() / (np.sqrt((g ** 2).sum()) / len(x))


n = len(T)
if n == 0:
    print('discovery 2024-01..2025-06: 0 signals -> FAIL (n < 20)')
else:
    m, mb = T.ret.mean(), T.basket.mean()
    t = t_week(T.ret, T.d0)
    ok = n >= 20 and m > 0 and t >= 1.5 and m - mb >= 0.002
    print(f'discovery 2024-01..2025-06: signals {n}, mean {m * 100:+.3f}%, t_day(week) {t:.2f}, hit {(T.ret > 0).mean():.0%}, '
          f'mean hold {T.hold.mean():.2f} sessions | basket mean {mb * 100:+.3f}%, pick - basket {(m - mb) * 100:+.3f}% -> {"PASS" if ok else "FAIL"}')
    print('picks:', T.pick.value_counts().to_dict())
    print(T.assign(ret=(T.ret * 100).round(2), basket=(T.basket * 100).round(2)).to_string(index=False))
