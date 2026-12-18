"""Swing desk screen of the every-day families (head of desk, 2026-12-18). Discovery only.

PRE-REGISTERED BAR (written and committed before the first run, 2026-12-18):
  a slice is a WINNER only if ALL hold, on discovery 2024-01..2025-06, net of 10 bps,
  SPY-adjusted (xout), clustered t (week for d5, month for d10):
    1. n >= 100
    2. t_day >= 2.0
    3. both halves (split at the median date) positive
    4. ex-crash (no 2025-03/04) mean > 0 with t_day >= 1.5
    5. mean beats its family baseline by >= 20 bps
  Everything else is a dead end. About 28 slices run, so ~1.4 false t >= 2 are expected
  by chance; validation, used once, decides any winner.

Families:
  A laggard catch-up (every table): name lagging its sector over 5 days while the sector is up,
    no earnings that day; long d5/d10. Baseline: every name, every day, long (E-dclose-*).
  B abnormal volume, flat price (every table): relvol top 5%, |day return| < 0.5 ATR, no earnings;
    direction from where it closed. Baseline: E-dclose-d5.
  C gap-up fade by sector and size (bias table, against_gap dopen d5). Baseline: B-dopen-d5.F.1.
  D short interest on the gap-up fade (bias table). Baseline: B-dopen-d5.F.1.
Run: PYTHONPATH=. .venv/bin/python research_desk/reports/2026-12-18-every_family_screen.py"""
import numpy as np, pandas as pd
from research_desk import tree as T
from research_desk.build import load_table

ROWS = []
def show(fam, tag, x, side, dec, hold, base_mean):
    s = T.rstats(x, side, dec, hold)
    if not s.get('n'):
        print(f'{fam} {tag:55s} n=0'); return
    e = T.rstats(T.ex_crash(x), side, dec, hold)
    dt = pd.to_datetime(x['date']); mid = dt.sort_values().iloc[len(dt) // 2]
    h1 = T.rstats(x[dt < mid], side, dec, hold).get('mean_bps', np.nan); h2 = T.rstats(x[dt >= mid], side, dec, hold).get('mean_bps', np.nan)
    ok = (s['n'] >= 100 and s['t_day'] >= 2.0 and h1 > 0 and h2 > 0 and e.get('mean_bps', -1) > 0
          and e.get('t_day', 0) >= 1.5 and s['mean_bps'] - base_mean >= 20)
    ROWS.append((fam, tag, ok))
    print(f"{fam} {tag:55s} n={s['n']:6d} {s['mean_bps']:7.1f} t_day {s['t_day']:5.2f} halves {h1:6.1f}/{h2:6.1f} exc {e.get('mean_bps', np.nan):6.1f} ({e.get('t_day', np.nan):4.2f}) vs base {base_mean:6.1f} -> {'WINNER' if ok else 'dead'}")

ev = load_table(False, 'every'); ev = ev[ev.earn_8k.fillna(1) == 0]  # no results that day (and issuer known)
b5 = T.rstats(load_table(False, 'every'), 'long', 'dclose', 'd5')['mean_bps']
b10 = T.rstats(load_table(False, 'every'), 'long', 'dclose', 'd10')['mean_bps']
print(f'baselines: every-day long dclose d5 {b5}, d10 {b10}')
q = ev.d0_rel_sector5.quantile([.1, .9])
lag = ev[(ev.d0_rel_sector5 <= q.iloc[0]) & (ev.d0_sector_ret5 > 0)]
show('A', 'laggard (rel5 bottom decile, sector 5d up), long d5', lag, 'long', 'dclose', 'd5', b5)
show('A', 'laggard ..., long d10', lag, 'long', 'dclose', 'd10', b10)
show('A', 'laggard, sector 5d in its top tercile, long d5', lag[lag.d0_sector_ret5 >= ev.d0_sector_ret5.quantile(2 / 3)], 'long', 'dclose', 'd5', b5)
show('A', 'laggard, own 5d return < 0 (fell while sector rose), long d5', lag[lag.d0_ret5 < 0], 'long', 'dclose', 'd5', b5)
show('A', 'leader (rel5 top decile, sector 5d down), short d5', ev[(ev.d0_rel_sector5 >= q.iloc[1]) & (ev.d0_sector_ret5 < 0)], 'short', 'dclose', 'd5', -b5)

rv = ev.d0_relvol.quantile(.95)
flat = ev[(ev.d0_relvol >= rv) & (ev.d0_ret.abs() < 0.5 * ev.pre_atr_pct)]
show('B', 'volume shock flat day, long d5', flat, 'long', 'dclose', 'd5', b5)
show('B', 'volume shock flat, closed high (>=0.7), long d5', flat[flat.d0_close_pos >= 0.7], 'long', 'dclose', 'd5', b5)
show('B', 'volume shock flat, closed low (<=0.3), short d5', flat[flat.d0_close_pos <= 0.3], 'short', 'dclose', 'd5', -b5)
show('B', 'volume shock flat, long d10', flat, 'long', 'dclose', 'd10', b10)

g = load_table(False, 'bias'); up = g[g.gap_dir > 0]
bf = T.rstats(up, 'against_gap', 'dopen', 'd5')['mean_bps']
print(f'baseline gap-up fade (B-dopen-d5.F.1 on this load): {bf}')
for sec in sorted(up.sector.dropna().unique()):
    show('C', f'gap-up fade, sector {sec}', up[up.sector == sec], 'against_gap', 'dopen', 'd5', bf)
mq = up.pre_mcap.quantile([1 / 3, 2 / 3])
show('C', 'gap-up fade, market cap bottom tercile', up[up.pre_mcap <= mq.iloc[0]], 'against_gap', 'dopen', 'd5', bf)
show('C', 'gap-up fade, market cap top tercile', up[up.pre_mcap >= mq.iloc[1]], 'against_gap', 'dopen', 'd5', bf)
show('C', 'gap-up fade, turnover20 top tercile', up[up.pre_turnover20 >= up.pre_turnover20.quantile(2 / 3)], 'against_gap', 'dopen', 'd5', bf)
dq = up.pre_dtc.quantile([1 / 3, 2 / 3])
show('D', 'gap-up fade, days-to-cover top tercile', up[up.pre_dtc >= dq.iloc[1]], 'against_gap', 'dopen', 'd5', bf)
show('D', 'gap-up fade, days-to-cover bottom tercile', up[up.pre_dtc <= dq.iloc[0]], 'against_gap', 'dopen', 'd5', bf)
show('D', 'gap-up fade, short interest rising (si_chg top tercile)', up[up.pre_si_chg_pct >= up.pre_si_chg_pct.quantile(2 / 3)], 'against_gap', 'dopen', 'd5', bf)
show('D', 'gap-up fade, short interest falling (si_chg bottom tercile)', up[up.pre_si_chg_pct <= up.pre_si_chg_pct.quantile(1 / 3)], 'against_gap', 'dopen', 'd5', bf)
print(f'slices {len(ROWS)}, winners {sum(r[2] for r in ROWS)}:', [r[1] for r in ROWS if r[2]])

# Follow-up on the winners (family rule, 2026-12-17: a gap-fade cut counts only if it beats the
# parent on the QC liquid set, ADV >= $100M and price >= $5).
liq = up[(up.pre_avgvol20 * up.prev_c >= 100e6) & (up.prev_c >= 5)]
bl = T.rstats(liq, 'against_gap', 'dopen', 'd5')
print(f"liquid-set parent: n={bl['n']} {bl['mean_bps']} t_day {bl['t_day']}")
for tag, m in [('XLE', liq.sector == 'XLE'), ('XLV', liq.sector == 'XLV'), ('XLY', liq.sector == 'XLY'),
               ('mcap bottom tercile', liq.pre_mcap <= mq.iloc[0]), ('turnover top tercile', liq.pre_turnover20 >= up.pre_turnover20.quantile(2 / 3))]:
    s = T.rstats(liq[m], 'against_gap', 'dopen', 'd5'); u = T.rstats(liq[m], 'against_gap', 'dopen', 'd5', adjusted=False)
    print(f"liquid {tag:22s} n={s.get('n', 0):5d} {s.get('mean_bps', float('nan')):7.1f} t_day {s.get('t_day', float('nan')):5.2f} | unhedged {u.get('mean_bps', float('nan')):6.1f} | signal days {liq[m].date.nunique()}")
