"""Where did N=40's gross go? Pairs QC orders (entry->exit by symbol, hedge->unhedge by tag)
for the MOO N=20 and N=40 runs and splits P&L by leg, by overlap with N=20, and by window.
Mechanics only; the characteristics split (gap size) is restricted to discovery dates.
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/qc/2026-12-16-gap_fade_pair_n40-orders_diag.py"""
import numpy as np, pandas as pd
Q = 'research_desk/reports/qc/2026-12-16-gap_fade_pair_moo'
def trades(f):
    o = pd.read_csv(f + '.orders.csv.gz'); o['time'] = pd.to_datetime(o.time)
    o['kind'] = o.tag.fillna('').str.split().str[0]
    o['ref'] = np.where(o.kind.isin(['hedge', 'unhedge']), o.tag.str.split().str[1], o.symbol)
    rows = []
    for kind_in, kind_out, leg in [('entry', 'exit', 'stock'), ('hedge', 'unhedge', 'spy')]:
        for ref, g in o[o.kind.isin([kind_in, kind_out, 'Liquidate'] if leg == 'stock' else [kind_in, kind_out])].groupby('ref'):
            g = g.sort_values('id'); open_ = None
            for _, r in g.iterrows():
                if r.kind == kind_in: open_ = r
                elif open_ is not None:
                    rows.append(dict(leg=leg, sym=ref, t0=open_.time, t1=r.time, q=open_.quantity, q_out=r.quantity, p0=open_.price, p1=r.price, tag=open_.tag)); open_ = None
            if open_ is not None:
                rows.append(dict(leg=leg, sym=ref, t0=open_.time, t1=pd.NaT, q=open_.quantity, q_out=np.nan, p0=open_.price, p1=np.nan, tag=open_.tag))
    t = pd.DataFrame(rows); t['pnl'] = t.q * (t.p1 - t.p0); t['notional'] = (t.q * t.p0).abs()
    t['day'] = t.t0.dt.tz_convert('America/New_York').dt.date
    return t, o
t20, o20 = trades(Q); t40, o40 = trades(Q + '_n40')
for nm, t, o in [('N20', t20, o20), ('N40', t40, o40)]:
    s = t[t.leg == 'stock']; h = t[t.leg == 'spy']
    print(f"{nm}: stock trades {len(s)} (open at end {s.p1.isna().sum()}) stock pnl ${s.pnl.sum():,.0f} | spy legs {len(h)} spy pnl ${h.pnl.sum():,.0f} | gross ${t.pnl.sum():,.0f}")
    print(f"     stock bps/trade mean {(s.pnl/s.notional).mean()*1e4:.1f} | avg ticket ${s.notional.mean():,.0f} | entries w/o hedge {len(s)-len(h)}")
    beta = s.tag.str.extract(r'beta=([\d.]+)')[0].astype(float)
    hn = h.set_index(['sym', 'day']).notional; sn = s.set_index(['sym', 'day'])
    ratio = (hn.reindex(sn.index) / sn.notional).fillna(0).values
    print(f"     hedge/stock notional: mean {ratio.mean():.2f} vs mean beta {beta.mean():.2f}; |ratio-beta| mean {np.abs(ratio-beta.values).mean():.2f}")
# overlap
k20 = set(zip(t20[t20.leg=='stock'].sym, t20[t20.leg=='stock'].day))
s40 = t40[t40.leg == 'stock'].copy(); s40['in20'] = [(a, b) in k20 for a, b in zip(s40.sym, s40.day)]
h40 = t40[t40.leg == 'spy'].copy(); h40['in20'] = [(a, b) in k20 for a, b in zip(h40.sym, h40.day)]
for v in [True, False]:
    s = s40[s40.in20 == v]; h = h40[h40.in20 == v]
    print(f"N40 {'shared with N20' if v else 'extra (not in N20)'}: n {len(s)} stock ${s.pnl.sum():,.0f} ({(s.pnl/s.notional).mean()*1e4:.1f} bps) spy ${h.pnl.sum():,.0f} -> per-pair ${(s.pnl.sum()+h.pnl.sum())/max(len(s),1):.2f}")
s20 = t20[t20.leg=='stock']; print(f"N20 same pairs, bps: {(s20.pnl/s20.notional).mean()*1e4:.1f}")
# gap mix, discovery dates only
for nm, s in [('N40 shared', s40[s40.in20]), ('N40 extra', s40[~s40.in20])]:
    d = s[(pd.to_datetime(s.day) >= '2024-01-01') & (pd.to_datetime(s.day) <= '2025-06-30')]
    sig = d.tag.str.extract(r'prev_c=([\d.]+) signal=([\d.]+)').astype(float); gap = sig[1] / sig[0] - 1
    print(f"discovery dates {nm}: n {len(d)} median premarket gap {gap.median()*100:.1f}% stock {(d.pnl/d.notional).mean()*1e4:.1f} bps")
# same pairs in N20
s20 = t20[t20.leg == 'stock'].copy(); k40 = set(zip(s40.sym, s40.day)); sh = s20[[ (a, b) in k40 for a, b in zip(s20.sym, s20.day)]]
print(f"N20 on the pairs shared with N40: n {len(sh)} stock {(sh.pnl/sh.notional).mean()*1e4:.1f} bps")
# hedge rounding: realised hedge notional / (beta x stock notional), per entry (first match by sym+day)
for nm, t in [('N20', t20), ('N40', t40)]:
    s = t[t.leg == 'stock'].drop_duplicates(['sym', 'day']).set_index(['sym', 'day'])
    h = t[t.leg == 'spy'].drop_duplicates(['sym', 'day']).set_index(['sym', 'day']).notional.reindex(s.index).fillna(0)
    beta = s.tag.str.extract(r'beta=([\d.]+)')[0].astype(float)
    want = beta * s.notional; hr = (h / want).replace([np.inf], np.nan)
    print(f"{nm}: hedge achieved / wanted: median {hr.median():.2f}, mean {hr.mean():.2f}; zero-hedge entries with beta>0 {int(((h==0)&(beta>0)).sum())}; SPY notional short of target ${(want-h).sum()/len(s):,.0f}/trade")
# crowding: how many entries the day had (N40 run), and the extra slots
e = s40.groupby('day').size(); s40['day_n'] = s40.day.map(e)
for lo, hi in [(1, 5), (5, 10), (10, 20), (20, 99)]:
    m = (s40.day_n >= lo) & (s40.day_n < hi); x = s40[m]
    print(f"N40 entries on days with {lo}-{hi-1} entries: n {m.sum()} stock {(x.pnl/x.notional).mean()*1e4:.1f} bps")
# capital: notional traded and pair bps on notional; exit timing
for nm, t, o in [('N20', t20, o20), ('N40', t40, o40)]:
    s = t[t.leg == 'stock']; done = s.p1.notna()
    tt = t[t.p1.notna()]
    print(f"{nm}: stock notional traded ${s.notional.sum()/1e6:.2f}M, pair gross / stock notional {tt.pnl.sum()/s[done].notional.sum()*1e4:.1f} bps; "
          f"exit times {o[o.kind=='exit'].time.dt.tz_convert('America/New_York').dt.strftime('%H:%M').value_counts().head(2).to_dict()}; "
          f"hold sessions median {np.median(np.busday_count(s[done].t0.dt.date.values.astype('datetime64[D]'), s[done].t1.dt.date.values.astype('datetime64[D]'))):.0f}")
# same events in the desk's discovery table: is the extra set weak in our data too?
from research_desk import tree as T
dd = T.window(pd.read_csv('research_desk/data/daily_discovery.csv.gz', keep_default_na=False, na_values=['']), 'discovery')
dd['day'] = pd.to_datetime(dd.date).dt.date
for nm, s in [('shared', s40[s40.in20]), ('extra', s40[~s40.in20])]:
    m = s.merge(dd[['symbol', 'day', 'xout_dopen_d5', 'gap_pct']], left_on=['sym', 'day'], right_on=['symbol', 'day'])
    print(f"desk table, N40 {nm} events on discovery dates: matched {len(m)}, desk net {(-m.xout_dopen_d5.mean()-0.001)*1e4:.1f} bps, QC stock leg {(m.pnl/m.notional).mean()*1e4:.1f} bps")
disc = s40[(pd.to_datetime(s40.day) >= '2024-01-01') & (pd.to_datetime(s40.day) <= '2025-06-30')]
keys = set(zip(dd.symbol, dd.day)); disc = disc.assign(in_desk=[(a, b) in keys for a, b in zip(disc.sym, disc.day)])
sig = disc.tag.str.extract(r'prev_c=([\d.]+) signal=([\d.]+)').astype(float); disc['opengap'] = disc.p0 / sig[0] - 1
for k, g in disc.groupby(['in20', 'in_desk']):
    print(f"discovery dates, in N20={k[0]}, in desk table={k[1]}: n {len(g)} QC stock {(g.pnl/g.notional).mean()*1e4:.1f} bps, open gap <3%: {(g.opengap<0.03).mean():.0%}")
