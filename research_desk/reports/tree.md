# Hypothesis tree

Nodes: 40 · tested in discovery: 40 · slices scanned by `split`: 1899 · expected false 'promising' by chance at t>=2.0: ~44.6 (validation and holdout exist to catch these)

Status counts: failed_validation 4, holdout_fail 2, promising 4, pruned 27, too_few 3

```
F1 [pruned] against_gap or15->eod n=2596 mean=31.1bps t=5.06 hit=0.521 :: or15_ret_with_gap < 0
  F1.1 [promising] against_gap or15->eod n=866 mean=119.1bps t=9.6 hit=0.607 :: (or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)
    F1.1.1 [pruned] against_gap or15->d5 n=866 mean=91.8bps t=2.78 hit=0.499 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (True)
    F1.1.2 [promising] against_gap or15->eod n=273 mean=197.9bps t=7.92 hit=0.681 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (or15_pb_poc_dist >= 0.0366)
    F1.1.3 [promising] against_gap or15->eod n=199 mean=227.1bps t=7.03 hit=0.714 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and ((gap_pct >= 0.05 or gap_pct <= -0.05))
F2 [holdout_fail] long close->d5 n=2714 mean=165.4bps t=11.59 hit=0.59 | val n=237 71.9bps :: gap_dir < 0
  F2.1 [holdout_fail] long close->d5 n=1559 mean=240.4bps t=12.26 hit=0.639 | val n=77 157.5bps :: (gap_dir < 0) and (pre_above_ema20 == 0)
PB-delta_or15 [pruned] with_gap pb_delta_or15->eods n=2273 mean=-27.7bps t=-7.09 hit=0.241 :: True
PB-delta_prev [pruned] with_gap pb_delta_prev->eods n=825 mean=-46.2bps t=-7.89 hit=0.229 :: True
PB-ema9_5m [pruned] with_gap pb_ema9_5m->eods n=3068 mean=-23.0bps t=-6.89 hit=0.243 :: True
  PB-ema9_5m.1 [pruned] with_gap pb_ema9_5m->eod n=3068 mean=-48.2bps t=-8.33 hit=0.45 :: True
PB-gap50 [pruned] with_gap pb_gap50->eods n=1771 mean=-38.3bps t=-9.97 hit=0.261 :: True
PB-or15 [pruned] with_gap pb_or15->eods n=3123 mean=-30.8bps t=-10.16 hit=0.264 :: True
PB-pm_ext [pruned] with_gap pb_pm_ext->eods n=1230 mean=-17.8bps t=-3.04 hit=0.27 :: True
  PB-pm_ext.1 [pruned] with_gap pb_pm_ext->eod n=1231 mean=-30.7bps t=-3.61 hit=0.447 :: True
    PB-pm_ext.1.1 [failed_validation] with_gap pb_pm_ext->eod n=198 mean=75.1bps t=4.0 hit=0.576 | val n=41 -34.5bps :: pre_dist_hi252 >= -0.07
      PB-pm_ext.1.1.1 [pruned] with_gap pb_pm_ext->eod n=266 mean=-8.0bps t=-0.49 hit=0.508 :: or15_pb_vwap_dist < 0.0034
      PB-pm_ext.1.1.2 [pruned] with_gap pb_pm_ext->eod n=704 mean=-52.0bps t=-4.34 hit=0.432 :: pre_h1_ema_spread < 0.0015
    PB-pm_ext.1.2 [failed_validation] with_gap pb_pm_ext->eod n=463 mean=36.8bps t=2.8 hit=0.551 | val n=85 -9.4bps :: pre_above_ema50 == 1
    PB-pm_ext.1.3 [pruned] with_gap pb_pm_ext->eod n=520 mean=-12.7bps t=-0.92 hit=0.5 :: or15_pb_pm_ext_dist < 0.0065
PB-poc [pruned] with_gap pb_poc->eods n=817 mean=-60.4bps t=-10.87 hit=0.204 :: True
PB-prev_ext [pruned] with_gap pb_prev_ext->eods n=1127 mean=-34.1bps t=-6.78 hit=0.297 :: True
PB-va_edge [pruned] with_gap pb_va_edge->eods n=1074 mean=-49.9bps t=-10.39 hit=0.25 :: True
PB-vwap [pruned] with_gap pb_vwap->eods n=2722 mean=-20.7bps t=-5.56 hit=0.252 :: True
  PB-vwap.1 [pruned] with_gap pb_vwap->eod n=2722 mean=-49.8bps t=-7.83 hit=0.455 :: True
    PB-vwap.1.1 [pruned] with_gap pb_vwap->eod n=431 mean=-8.4bps t=-0.56 hit=0.51 :: or15_pb_pm_ext_dist < 0.0065
      PB-vwap.1.1.1 [pruned] with_gap pb_vwap->eod n=759 mean=-81.7bps t=-6.88 hit=0.439 :: or15_ret_with_gap < 0.004
    PB-vwap.1.2 [promising] with_gap pb_vwap->eod n=810 mean=26.6bps t=2.71 hit=0.54 :: pre_atr_pct < 0.027
    PB-vwap.1.3 [pruned] against_gap pb_vwap->eod n=2722 mean=29.8bps t=4.68 hit=0.517 :: True
R0 [pruned] with_gap open->eod n=5484 mean=-32.2bps t=-5.99 hit=0.451 :: True
R1 [pruned] with_gap close->d2 n=5484 mean=13.1bps t=1.86 hit=0.507 :: True
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- hit=- :: news_cat == 'earnings'
R4 [failed_validation] against_gap open->eod n=5484 mean=12.2bps t=2.27 hit=0.526 | val n=508 -39.3bps :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=1034 mean=8.7bps t=0.57 hit=0.502 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=2661 mean=-73.8bps t=-12.66 hit=0.416 :: gap_pct >= 0.02 and pre_open_above_vah == 1
  R7.1 [pruned] short or15->eod n=2661 mean=53.8bps t=9.22 hit=0.548 :: (gap_pct >= 0.02 and pre_open_above_vah == 1) and (True)
S1 [pruned] with_gap close->d2 n=1392 mean=-41.9bps t=-3.44 hit=0.449 :: day_gap_held == 1 and day_close_pos > 0.7
S2 [failed_validation] against_gap close->d1 n=1392 mean=36.1bps t=4.2 hit=0.55 | val n=153 0.1bps :: day_gap_held == 1 and day_close_pos > 0.7
```
