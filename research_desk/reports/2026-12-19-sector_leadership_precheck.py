"""Desk pre-check of PB (pre-registered with the head of desk, approved 2026-12-19 19:11 UTC; this header
and bar committed before the first run). Sector-ETF leadership rotation; vehicle later = sector-ETF calls.
Data: the 11 SPDR sector ETFs' daily close-to-close returns, read from the every table's d0_sector_ret
(one value per sector and session; discovery 2024-01..2025-06 only).
Rule: on every 10th session (the first once 20 sessions of history exist), rank the 11 sectors by their
20-session return through that close; buy the top 2 equal-weight at that close, hold 10 sessions (to the
close of the next rebalance day). Cost: 10 bps per round trip, charged to the strategy.
Benchmark: equal-weight all 11 sectors over the same 10 sessions (not charged). Excess = strategy - bench.
Bar (n = non-overlapping periods, about 36): mean excess > 0; t >= 1.5 (periods are non-overlapping, plain
t); both halves (by period order) positive; still positive with the best period removed.
A fail is reported and the idea dropped: no tuning of the 20-session formation, N=2 or the 10-session hold.
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/2026-12-19-sector_leadership_precheck.py
RESULT (first run, 2026-12-19, after 2aa1c6f committed this header): FAIL. 35 periods, mean excess
-0.066% per 10 sessions, t -0.18, hit 51%, halves -0.285%/+0.141%, ex-best -0.172%. The top-2 by 20-session
return earn the basket's return minus cost: no short-horizon sector momentum in 2024-01..2025-06. Dropped."""
import numpy as np, pandas as pd

FORM, HOLD, TOP, COST = 20, 10, 2, 0.0010
d = pd.read_csv('research_desk/data/every_discovery.csv.gz', usecols=['date', 'sector', 'd0_sector_ret'],
                parse_dates=['date']).dropna()
R = d.drop_duplicates(['sector', 'date']).pivot(index='date', columns='sector', values='d0_sector_ret').sort_index()
print(f'sectors {list(R.columns)}; sessions {len(R)} ({R.index[0]:%Y-%m-%d}..{R.index[-1]:%Y-%m-%d}); '
      f'missing cells {int(R.isna().sum().sum())}')
R = R.fillna(0.0)
G = (1 + R).cumprod()
rows = []
for i in range(FORM, len(R) - HOLD, HOLD):
    form = G.iloc[i] / G.iloc[i - FORM] - 1
    top = form.nlargest(TOP).index.tolist()
    fwd = G.iloc[i + HOLD] / G.iloc[i] - 1
    strat = fwd[top].mean() - COST
    bench = fwd.mean()
    rows.append(dict(d0=R.index[i], top='+'.join(top), strat=strat, bench=bench, ex=strat - bench))
T = pd.DataFrame(rows)
n = len(T)
m, s = T.ex.mean(), T.ex.std(ddof=1)
t = m / (s / np.sqrt(n))
h = n // 2
h1, h2 = T.ex.iloc[:h].mean(), T.ex.iloc[h:].mean()
drop_best = T.ex.drop(T.ex.idxmax()).mean()
ok = m > 0 and t >= 1.5 and h1 > 0 and h2 > 0 and drop_best > 0
print(f'periods {n}, mean excess {m * 100:+.3f}% per 10 sessions, t {t:.2f}, hit {(T.ex > 0).mean():.0%}, '
      f'halves {h1 * 100:+.3f}%/{h2 * 100:+.3f}%, ex-best {drop_best * 100:+.3f}% -> {"PASS" if ok else "FAIL"}')
print(f'strategy mean {T.strat.mean() * 100:+.3f}% (net), bench mean {T.bench.mean() * 100:+.3f}%')
print('top-2 picks:', T.top.str.split('+').explode().value_counts().to_dict())
print(T.assign(strat=(T.strat * 100).round(2), bench=(T.bench * 100).round(2), ex=(T.ex * 100).round(2)).to_string(index=False))
