"""Event desk, Wikipedia attention: power count and A1/T1/T2 exactly as pre-registered in
reports/strategy_drafts/EV-wiki-attention-preregistration.md (committed e991a41 before any return
was read). Discovery window only; never reads validation or holdout rows.
Run: python -m research_desk.wiki_screen"""
import math, random, statistics
from pathlib import Path
from datetime import date
import pandas as pd
from research_desk import wiki_attention as wa, everyday, odte_core as oc
COST = 0.001
HERE = Path(__file__).resolve().parent
raw = pd.read_csv(HERE / 'catalysts/wiki_pageviews.csv.gz')
pv = {a: dict(zip(g.date, g.views)) for a, g in raw.groupby('article')}
mp = pd.read_csv(HERE / 'catalysts/wiki_map.csv')
tab = pd.read_csv(HERE / 'data/every_discovery.csv.gz',
                  usecols=['symbol', 'date', 'prev_c', 'pre_avgvol20', 'pre_mcap', 'pre_ret5', 'xout_dopen_d10'])
tab = everyday.add_pre_tight(tab)
tab['date'] = pd.to_datetime(tab['date']).dt.date
assert tab['date'].max() <= date(2025, 6, 30)          # discovery only
sess = sorted(d for d in tab['date'].unique() if date(2024, 1, 2) <= d <= date(2025, 6, 30))
ds = wa.decision_sessions(sess, hold=10)
print('decision sessions', len(ds), ds[0], ds[-1], 'halves', sum(d <= date(2024, 9, 30) for d in ds), sum(d > date(2024, 9, 30) for d in ds),
      'ex-crash', sum(not (date(2025, 3, 1) <= d <= date(2025, 4, 30)) for d in ds))
views = {}
for t, a in zip(mp.ticker, mp.article):
    if a in pv:
        views[t] = wa.as_series({date.fromisoformat(k): v for k, v in pv[a].items()}, date(2023, 1, 1), date(2025, 6, 30))
sc = wa.scores(views, ds)
x = tab[tab.pre_tight == 1].rename(columns={'date': 'session'}).merge(sc, on=['symbol', 'session'])
x = x.dropna(subset=['xout_dopen_d10'])
x['net'] = x['xout_dopen_d10'] - COST
x['rk'] = x.groupby('session')['aa'].rank(ascending=False, method='first')
x['n'] = x.groupby('session')['aa'].transform('size')
x['top'] = x['rk'] <= x['n'] // 10
x['small'] = x['pre_mcap'] <= x.groupby('session')['pre_mcap'].transform('median')
x['quiet'] = x['pre_ret5'].abs() <= x.groupby('session')['pre_ret5'].transform(lambda s: s.abs().median())
print('periods', x.session.nunique(), 'names/period median', x.groupby('session').size().median(), 'top rows', int(x.top.sum()))

def report(name, sel):
    s = x[sel]
    c = oc.cell([(r.session, r.net, r.net, 1.0) for r in s.sort_values('session').itertuples()])
    per = s.groupby('session')['net'].mean()
    uni = x.groupby('session')['net'].mean()
    exc = (per - uni.reindex(per.index))
    def pt(v):
        return v.mean() / (v.std(ddof=1) / math.sqrt(len(v))) if len(v) > 2 else float('nan')
    # control: the same names on other decision sessions where they are not top, sampled 1:1
    rnd = random.Random(20261222)
    pool = x[~x.top].groupby('symbol')
    ctrl = []
    for r in s.itertuples():
        if r.symbol in pool.groups:
            g = pool.get_group(r.symbol)
            ctrl.append(g.iloc[rnd.randrange(len(g))].net)
    cc = oc.cell([(date(2024, 1, 1), v, v, 1.0) for v in ctrl]) if len(ctrl) > 2 else {'n': 0}
    cc_vals = {'n': len(ctrl), 'vals': ctrl, 'mean': statistics.mean(ctrl)} if ctrl else {'n': 0}
    sv = {'n': len(s), 'vals': list(s.net), 'mean': s.net.mean()}
    h1 = per[[d <= date(2024, 9, 30) for d in per.index]]; h2 = per[[d > date(2024, 9, 30) for d in per.index]]
    exc_cr = per[[not (date(2025, 3, 1) <= d <= date(2025, 4, 30)) for d in per.index]]
    print(f"{name}: n={len(s)} periods={len(per)} mean={s.net.mean()*100:+.2f}% t_wk={c.get('t', float('nan')):.2f} "
          f"| period t={pt(per):.2f} period hit={(per > 0).mean()*100:.0f}% | h1={h1.mean()*100:+.2f}% h2={h2.mean()*100:+.2f}% "
          f"excrash={exc_cr.mean()*100:+.2f}% | vs EW universe {exc.mean()*100:+.2f}% t={pt(exc):.2f} "
          f"| control n={len(ctrl)} mean={statistics.mean(ctrl)*100:+.2f}% Welch t={oc.welch_t(sv, cc_vals):.2f}")

report('A1 top decile', x.top)
report('T1 top & small', x.top & x.small)
report('T2 top & quiet', x.top & x.quiet)
