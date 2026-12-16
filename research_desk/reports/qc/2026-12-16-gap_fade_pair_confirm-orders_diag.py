"""Confirm-variant check (2026-12-16): (1) what the 09:31-covered trades earned when held in the
plain MOO run (same symbol+date), stock leg and pair, by window; (2) cost of the 09:31 cover.
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/qc/2026-12-16-gap_fade_pair_confirm-orders_diag.py"""
import importlib.util, numpy as np, pandas as pd
spec = importlib.util.spec_from_file_location('n40', 'research_desk/reports/qc/2026-12-16-gap_fade_pair_n40-orders_diag.py')
Q = 'research_desk/reports/qc/2026-12-16-gap_fade_pair_moo'
src = open(spec.origin).read().split('t20, o20 = trades(Q)')[0]; ns = {}; exec(src, ns); trades = ns['trades']
tm, om = trades(Q); tc, oc = trades(Q + '_confirm')
cov = oc[oc.tag.fillna('').str.startswith('unconfirmed')].copy()
cov['day'] = cov.time.dt.tz_convert('America/New_York').dt.date
keys = set(zip(cov.symbol, cov.day)); print('covered at 09:31:', len(cov))
# (2) cover cost: fill vs the open the rule saw, and vs the MOO entry fill
cov['open_seen'] = cov.tag.str.extract(r'open=([\d.]+)')[0].astype(float)
ent = oc[oc.tag.fillna('').str.startswith('entry')].copy(); ent['day'] = ent.time.dt.tz_convert('America/New_York').dt.date
m = cov.merge(ent[['symbol', 'day', 'price']].rename(columns={'price': 'entry_fill'}), on=['symbol', 'day'])
print(f"cover fill vs open seen: median {((m.price/m.open_seen-1)*1e4).median():.1f} bps, mean {((m.price/m.open_seen-1)*1e4).mean():.1f} (cost to a short = fill above open)")
print(f"round trip entry->cover, short P&L: median {(-(m.price/m.entry_fill-1)*1e4).median():.1f} bps, mean {(-(m.price/m.entry_fill-1)*1e4).mean():.1f}")
# (1) the same trades held in plain MOO
s = tm[tm.leg == 'stock'].copy(); h = tm[tm.leg == 'spy'].copy()
s['grp'] = [(a, b) in keys for a, b in zip(s.sym, s.day)]
hp = h.groupby(['sym', 'day']).pnl.sum(); s['pair'] = s.pnl + hp.reindex(list(zip(s.sym, s.day))).fillna(0).values
s['win'] = np.where(pd.to_datetime(s.day) <= '2025-06-30', 'discovery+pre', 'after 2025-06')
for (g, w), x in s[s.p1.notna()].groupby(['grp', 'win']):
    print(f"plain MOO, {'covered-in-confirm' if g else 'kept'} / {w}: n {len(x)} stock {(x.pnl/x.notional).mean()*1e4:.1f} bps, pair {(x.pair/x.notional).mean()*1e4:.1f} bps, pair $ {x.pair.sum():,.0f}")
x = s[s.p1.notna()]
for g in [True, False]:
    y = x[x.grp == g]; print(f"plain MOO full period {'covered' if g else 'kept'}: n {len(y)} pair {(y.pair/y.notional).mean()*1e4:.1f} bps, $ {y.pair.sum():,.0f}")
