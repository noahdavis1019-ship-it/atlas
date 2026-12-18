"""Grade of the pre-registered RSI(2) regime filters (swing desk, 2026-12-18): bars from the
variant headers, numbers from each run's JSON, and the trades F2 dropped (in 'none', not in
'broad'), paired from the orders files.
Run: .venv/bin/python research_desk/reports/qc/2026-12-18-edge_rsi2_filters-grade.py"""
import json, pandas as pd
R = {}
for k in ('none', 'broad', 'atr'):
    d = json.load(open(f'research_desk/reports/qc/2026-12-18-edge_rsi2_futures_f_{k}.json'))
    s, r = d['statistics'], d['runtime_statistics']
    pct = lambda x: float(str(x).strip('%+').replace('%', '')) / 100 * (-1 if str(x).startswith('-') else 1)
    R[k] = dict(cagr=float(s['Compounding Annual Return'].strip('%')), dd=float(s['Drawdown'].strip('%')),
                n=int(r['AllTrades']), mean=float(r['MeanTradePct'].strip('%')), p2r=float(r['P2_Return'].strip('%')),
                p2dd=abs(float(r['P2_MaxDD'].strip('%'))), p2n=int(r['P2_Trades']), p2m=float(r['P2_MeanTradePct'].strip('%')))
for k, v in R.items():
    print(k, v, '| CAGR/DD', round(v['cagr'] / v['dd'], 3), '| P2 ret/DD', round(v['p2r'] / v['p2dd'], 2))
b, f2, f1 = R['none'], R['broad'], R['atr']
checks2 = {'CAGR/DD full': f2['cagr'] / f2['dd'] > b['cagr'] / b['dd'], 'mean full': f2['mean'] > b['mean'],
           'P2 ret/DD': f2['p2r'] / f2['p2dd'] > b['p2r'] / b['p2dd'], 'P2 mean': f2['p2m'] > b['p2m'], 'keeps >=60% trades': f2['n'] / b['n'] >= 0.6}
print('F2 (broad):', checks2, '->', 'PASS' if all(checks2.values()) else 'FAIL', f"(keeps {f2['n'] / b['n']:.0%})")
checks1 = {'P2 mean': f1['p2m'] > b['p2m'], 'P2 ret/DD': f1['p2r'] / f1['p2dd'] > b['p2r'] / b['p2dd']}
print('F1 (atr, judged on P2 only):', checks1, '->', 'PASS' if all(checks1.values()) else 'FAIL')
def trades(k):
    o = pd.read_csv(f'research_desk/reports/qc/2026-12-18-edge_rsi2_futures_f_{k}.orders.csv.gz')
    o['d'] = pd.to_datetime(o.time).dt.tz_convert('America/New_York').dt.date; o['kind'] = o.tag.str.split().str[0]
    out = []
    for sym, g in o[o.status == 3].sort_values('id').groupby('symbol'):
        op = None
        for _, x in g.iterrows():
            if x.kind == 'entry': op = x
            elif op is not None:
                out.append(dict(idx=sym[:3], d0=op.d, d1=x.d, ret=x.price / op.price - 1)); op = None
    return pd.DataFrame(out)
tn, tb = trades('none'), trades('broad')
kb = set(zip(tb.idx, tb.d0))
drop = tn[[(i, d) not in kb for i, d in zip(tn.idx, tn.d0)]].sort_values('d0')
added = tb[[(i, d) not in set(zip(tn.idx, tn.d0)) for i, d in zip(tb.idx, tb.d0)]]
print(f'dropped by F2: {len(drop)} trades, mean {drop.ret.mean() * 100:+.3f}%, sum {drop.ret.sum() * 100:+.2f}%, winners {(drop.ret > 0).mean():.0%}; '
      f'trades in broad but not in none: {len(added)}')
print(drop.assign(ret_pct=(drop.ret * 100).round(2))[['d0', 'd1', 'idx', 'ret_pct']].to_string(index=False))
print('dropped by year:', drop.groupby(pd.to_datetime(drop.d0).dt.year).ret.agg(['count', 'sum']).round(4).to_dict('index'))
common = tn.merge(tb, on=['idx', 'd0'], suffixes=('_n', '_b'))
print(f"trades in both runs: {len(common)}, mean (none) {common.ret_n.mean() * 100:+.3f}% vs (broad) {common.ret_b.mean() * 100:+.3f}% "
      f"(same entry, exits can differ: {int((common.d1_n != common.d1_b).sum())})")
print(f"F2-only trades: {len(added)}, mean {added.ret.mean() * 100:+.3f}%, sum {added.ret.sum() * 100:+.2f}%, winners {(added.ret > 0).mean():.0%}")
print(added.sort_values('d0').assign(ret_pct=(added.ret * 100).round(2))[['d0', 'd1', 'idx', 'ret_pct']].to_string(index=False))
