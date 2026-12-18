"""Swing/macro desk family screen (2026-12-18, head of desk / Noah's new direction). Discovery
only (2024-01..2025-06), net of the stage's costs, SPY-adjusted xout where the table has it.
Each printed line is one slice; scans are counted into the tree files.
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/2026-12-18-swing_family_screen.py"""
import numpy as np, pandas as pd
from research_desk import tree as T
rd = lambda p: T.window(pd.read_csv(f'research_desk/data/{p}.csv.gz', keep_default_na=False, na_values=['']), 'discovery')
def show(tag, x, side, dec, hold, base=None):
    s = T.rstats(x, side, dec, hold); e = T.rstats(T.ex_crash(x), side, dec, hold)
    b = f" | base {base['mean_bps']}" if base else ''
    print(f"{tag:58s} n={s['n']:5d} {s.get('mean_bps', float('nan')):7.1f} t_day {s.get('t_day', float('nan')):5.2f} | exc {e.get('mean_bps', float('nan')):7.1f} {e.get('t_day', float('nan')):5.2f}{b}")
    return s
def day_ret(x):
    g = x.gap_dir.replace(0, 1)
    return (1 + x.gap_pct) * (1 + x.d0_ret_oc_with_gap * g) - 1

print('== A. volume shock, flat price (control table: same names, quiet days)')
c = rd('daily_control_discovery'); c['day'] = day_ret(c)
flat = c[(c.d0_relvol >= c.d0_relvol.quantile(.9)) & (c.day.abs() < 0.5 * c.pre_atr_pct)]
bl = show('A0 control baseline long dclose d5', c, 'long', 'dclose', 'd5')
show('A1 volshock flat, long d5', flat, 'long', 'dclose', 'd5', bl)
show('A2 volshock flat, close_pos>=0.7, long d5', flat[flat.d0_close_pos >= 0.7], 'long', 'dclose', 'd5', bl)
show('A3 volshock flat, close_pos<=0.3, short d5', flat[flat.d0_close_pos <= 0.3], 'short', 'dclose', 'd5')
show('A4 volshock flat, close_pos>=0.7, long d10', flat[flat.d0_close_pos >= 0.7], 'long', 'dclose', 'd10')

print('== B. 52-week high')
d = rd('daily_discovery'); up = d[d.gap_dir > 0].copy()
openhi = (1 + up.gap_pct) * (1 + up.pre_dist_hi252)     # open / 252d high (prior)
base_f = show('B0 gap-up fade base, against dopen d5', up, 'against_gap', 'dopen', 'd5')
show('B1 gap-up opens ABOVE 252d high, with_gap dclose d5', up[openhi >= 1], 'with_gap', 'dclose', 'd5')
show('B2 ... above high & d0_relvol>=2, with_gap dclose d5', up[(openhi >= 1) & (up.d0_relvol >= 2)], 'with_gap', 'dclose', 'd5')
show('B3 gap-up opens 0-3% BELOW high, against dopen d5', up[(openhi < 1) & (openhi >= 0.97)], 'against_gap', 'dopen', 'd5', base_f)
show('B4 ... 0-3% below high & closed weak (<0.5), against dclose d5', up[(openhi < 1) & (openhi >= 0.97) & (up.d0_close_pos < 0.5)], 'against_gap', 'dclose', 'd5')
cn = c[c.pre_dist_hi252 >= -0.02]
show('B5 quiet day within 2% of 252d high, long dclose d5', cn, 'long', 'dclose', 'd5', bl)

print('== C. big index days, next-day reversal (proxy table, index group)')
p = rd('daily_proxy_discovery'); ix = p[p.pre_group == 'index'].copy(); ix['day'] = day_ret(ix)
show('C0 index long dclose d1 base', ix, 'long', 'dclose', 'd1')
show('C1 index day > +1.5%, short dclose d1', ix[ix.day > 0.015], 'short', 'dclose', 'd1')
show('C2 index day < -1.5%, long dclose d1', ix[ix.day < -0.015], 'long', 'dclose', 'd1')
show('C3 index day < -1.5%, long dclose d2', ix[ix.day < -0.015], 'long', 'dclose', 'd2')

print('== D. options-expiration week (third Friday), gap-up fade')
dt = pd.to_datetime(up.date)
fri3 = dt.apply(lambda t: (pd.Timestamp(t.year, t.month, 1) + pd.offsets.WeekOfMonth(week=2, weekday=4)))
opexwk = (dt <= fri3) & (dt > fri3 - pd.Timedelta(days=5))
show('D1 gap-up in opex week, against dopen d5', up[opexwk], 'against_gap', 'dopen', 'd5', base_f)
show('D2 gap-up not in opex week, against dopen d5', up[~opexwk], 'against_gap', 'dopen', 'd5', base_f)

print('== E. gap-fade refinement (gap-ups, against dopen d5; base above)')
q = up.pre_ret20.quantile([1/3, 2/3])
show('E1 prior 20d run-up top tercile', up[up.pre_ret20 >= q.iloc[1]], 'against_gap', 'dopen', 'd5', base_f)
show('E2 prior 20d run-up bottom tercile', up[up.pre_ret20 <= q.iloc[0]], 'against_gap', 'dopen', 'd5', base_f)
show('E3 below the 50-day EMA (pre_above_ema50==0)', up[up.pre_above_ema50 == 0], 'against_gap', 'dopen', 'd5', base_f)
m = rd('features_discovery'); mu = m[(m.gap_dir > 0) & m.pre_pm_vol_ratio.notna()]
qq = mu.pre_pm_vol_ratio.quantile([1/3, 2/3])
show('E4 premarket volume top tercile (minute table), against open d5', mu[mu.pre_pm_vol_ratio >= qq.iloc[1]], 'against_gap', 'open', 'd5')
show('E5 premarket volume bottom tercile, against open d5', mu[mu.pre_pm_vol_ratio <= qq.iloc[0]], 'against_gap', 'open', 'd5')
