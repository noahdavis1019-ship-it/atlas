import numpy as np, pandas as pd
from research_desk import tree as T
rd = lambda p: pd.read_csv(p, keep_default_na=False, na_values=[''])
d = T.window(rd('research_desk/data/daily_discovery.csv.gz'), 'discovery')
d['date'] = pd.to_datetime(d['date'])
up = d[(d.gap_dir > 0) & (d.gap_pct >= 0.03)].copy()
up['adv'] = up.pre_avgvol20 * up.prev_c
liq = up[(up.adv >= 100e6) & (up.prev_c >= 5)].copy()
print('gap-ups', len(up), 'liquid half', len(liq), 'days', liq.date.nunique())
for nm, x in [('all', up), ('liquid', liq)]:
    s = T.rstats(x, 'against_gap', 'dopen', 'd5'); print(nm, 'dopen d5 net', s)
print('liquid unhedged', T.rstats(liq, 'against_gap', 'dopen', 'd5', adjusted=False))
print('liquid gross (excl 10bps) mean bps', round(-liq.xout_dopen_d5.mean()*1e4, 1))
# (2) 20-name cap: slots held 5 sessions; per day take candidates in order until full
days = sorted(d.date.unique()); di = {x: i for i, x in enumerate(days)}
liq['r'] = -liq.xout_dopen_d5
def sim(order, seed=0):
    rng = np.random.default_rng(seed); taken = []; exits = []
    for day, g in liq.groupby('date'):
        i = di[day]; exits = [e for e in exits if e > i]
        room = 20 - len(exits)
        if order == 'alpha': g = g.sort_values('symbol')
        elif order == 'random': g = g.sample(frac=1, random_state=int(rng.integers(1e9)))
        elif order == 'adv': g = g.sort_values('adv', ascending=False)
        elif order == 'gap': g = g.sort_values('gap_pct', ascending=False)
        t = g.iloc[:max(room, 0)]; taken += list(t.index); exits += [i + 5] * len(t)
    return taken
for o in ['alpha', 'random', 'adv', 'gap']:
    tk = sim(o); t = liq.loc[tk]; rest = liq.drop(tk)
    s = T.rstats(t, 'against_gap', 'dopen', 'd5')
    print(f'cap20 order={o}: taken n={len(t)} net {s["mean_bps"]} t_day {s["t_day"]} | not taken n={len(rest)} net {T.rstats(rest,"against_gap","dopen","d5")["mean_bps"]}')
# equity scale: each name 1/40 of equity
tk = sim('alpha'); t = liq.loc[tk]; yrs = len(days) / 252
print('alpha-cap trades/yr', round(len(t)/yrs), 'gross edge/yr on equity %', round(t.r.sum()/40/yrs*100, 2))
# slot utilisation
print('avg candidates/day', round(liq.groupby('date').size().mean(), 2), 'share of days with >=1', round(liq.date.nunique()/len(days), 3))
# (1) entry: minute table, open vs 15 min later (same names)
m = T.window(rd('research_desk/data/features_discovery.csv.gz'), 'discovery')
mu = m[(m.gap_dir > 0) & (m.gap_pct >= 0.03) & (m.prev_c >= 5)]
for c in ['open', 'or15']:
    print('minute table', c, 'd5', T.rstats(mu, 'against_gap', c, 'd5'))
mg = mu.merge(d[['symbol','date','open']].assign(date=lambda x: x.date.dt.strftime('%Y-%m-%d')), on=['symbol','date'], suffixes=('_m','_d'))
dif = (mg.open_m / mg.open_d - 1) * 1e4
print('daily open vs minute-table open, bps: n', len(mg), 'mean', round(dif.mean(),2), 'median', round(dif.median(),2), 'p5/p95', round(dif.quantile(.05),1), round(dif.quantile(.95),1))
