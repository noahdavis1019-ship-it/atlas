# Hypothesis tree

Nodes: 43 · tested in discovery: 43 · slices scanned by `split`: 2413 · expected false 'promising' by chance at t>=2.0: ~56.5 (validation and holdout exist to catch these)

Status counts: failed_validation 4, promising 2, pruned 32, too_few 3, validated 2

```
F1 [pruned] against_gap or15->eod n=2596 mean=1.4bps t=0.3 t_day=0.16/336d hit=0.504 :: or15_ret_with_gap < 0
  F1.1 [pruned] against_gap or15->eod n=866 mean=15.8bps t=1.99 t_day=0.96/200d hit=0.529 :: (or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)
    F1.1.1 [pruned] against_gap or15->d5 n=866 mean=52.8bps t=2.06 t_day=1.4/200d hit=0.533 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (True)
    F1.1.2 [pruned] against_gap or15->eod n=273 mean=41.5bps t=2.59 t_day=0.95/71d hit=0.557 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (or15_pb_poc_dist >= 0.0366)
    F1.1.3 [pruned] against_gap or15->eod n=199 mean=67.4bps t=3.2 t_day=1.27/55d hit=0.588 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and ((gap_pct >= 0.05 or gap_pct <= -0.05))
F2 [validated] long close->d5 n=2714 mean=165.4bps t=11.59 t_day=-/-d hit=0.59 | val n=237 71.9bps :: gap_dir < 0
  F2.1 [validated] long close->d5 n=1559 mean=240.4bps t=12.26 t_day=-/-d hit=0.639 | val n=77 157.5bps :: (gap_dir < 0) and (pre_above_ema20 == 0)
PB-delta_or15 [pruned] with_gap pb_delta_or15->eods n=2273 mean=-18.3bps t=-5.47 t_day=-2.29/325d hit=0.283 :: True
PB-delta_prev [pruned] with_gap pb_delta_prev->eods n=825 mean=17.5bps t=3.61 t_day=1.01/217d hit=0.457 :: True
PB-ema9_5m [pruned] with_gap pb_ema9_5m->eods n=3068 mean=-19.7bps t=-6.72 t_day=-2.22/336d hit=0.275 :: True
  PB-ema9_5m.1 [pruned] with_gap pb_ema9_5m->eod n=3068 mean=-18.0bps t=-3.81 t_day=-0.94/336d hit=0.471 :: True
PB-gap50 [pruned] with_gap pb_gap50->eods n=1771 mean=8.7bps t=2.65 t_day=1.14/303d hit=0.433 :: True
PB-or15 [pruned] with_gap pb_or15->eods n=3123 mean=-9.0bps t=-3.55 t_day=-1.88/341d hit=0.341 :: True
PB-pm_ext [pruned] with_gap pb_pm_ext->eods n=1230 mean=-7.9bps t=-1.53 t_day=-0.73/264d hit=0.31 :: True
  PB-pm_ext.1 [pruned] with_gap pb_pm_ext->eod n=1231 mean=0.3bps t=0.05 t_day=0.02/264d hit=0.495 :: True
    PB-pm_ext.1.1 [failed_validation] with_gap pb_pm_ext->eod n=198 mean=75.1bps t=4.0 t_day=-/-d hit=0.576 | val n=41 -34.5bps :: pre_dist_hi252 >= -0.07
      PB-pm_ext.1.1.1 [pruned] with_gap pb_pm_ext->eod n=266 mean=13.2bps t=1.05 t_day=0.74/127d hit=0.549 :: or15_pb_vwap_dist < 0.0034
      PB-pm_ext.1.1.2 [pruned] with_gap pb_pm_ext->eod n=704 mean=-7.3bps t=-0.73 t_day=-0.22/180d hit=0.513 :: pre_h1_ema_spread < 0.0015
    PB-pm_ext.1.2 [failed_validation] with_gap pb_pm_ext->eod n=463 mean=36.8bps t=2.8 t_day=-/-d hit=0.551 | val n=85 -9.4bps :: pre_above_ema50 == 1
    PB-pm_ext.1.3 [pruned] with_gap pb_pm_ext->eod n=520 mean=6.5bps t=0.56 t_day=0.3/185d hit=0.512 :: or15_pb_pm_ext_dist < 0.0065
PB-poc [pruned] with_gap pb_poc->eods n=817 mean=17.8bps t=3.63 t_day=0.92/202d hit=0.471 :: True
PB-prev_ext [pruned] with_gap pb_prev_ext->eods n=1127 mean=8.0bps t=1.92 t_day=0.88/247d hit=0.437 :: True
PB-va_edge [pruned] with_gap pb_va_edge->eods n=1074 mean=17.6bps t=4.27 t_day=1.31/230d hit=0.485 :: True
PB-vwap [pruned] with_gap pb_vwap->eods n=2722 mean=-20.6bps t=-6.35 t_day=-2.06/326d hit=0.269 :: True
  PB-vwap.1 [pruned] with_gap pb_vwap->eod n=2722 mean=-20.9bps t=-3.98 t_day=-1.0/326d hit=0.459 :: True
    PB-vwap.1.1 [pruned] with_gap pb_vwap->eod n=431 mean=11.4bps t=0.93 t_day=0.49/166d hit=0.52 :: or15_pb_pm_ext_dist < 0.0065
      PB-vwap.1.1.1 [pruned] with_gap pb_vwap->eod n=759 mean=-20.6bps t=-2.36 t_day=-1.91/227d hit=0.477 :: or15_ret_with_gap < 0.004
    PB-vwap.1.2 [pruned] with_gap pb_vwap->eod n=810 mean=10.2bps t=1.08 t_day=0.9/222d hit=0.491 :: pre_atr_pct < 0.027
    PB-vwap.1.3 [pruned] against_gap pb_vwap->eod n=2722 mean=0.9bps t=0.17 t_day=0.04/326d hit=0.5 :: True
R0 [pruned] with_gap open->eod n=5484 mean=-12.7bps t=-2.78 t_day=-0.81/364d hit=0.464 :: True
R1 [pruned] with_gap close->d2 n=5484 mean=-36.7bps t=-6.48 t_day=-2.6/364d hit=0.455 :: True
  R1.1 [pruned] against_gap close->d2 n=5484 mean=16.7bps t=2.95 t_day=1.18/364d hit=0.52 :: True
    R1.1.1 [promising] against_gap close->d2 n=1825 mean=27.9bps t=3.8 t_day=2.65/297d hit=0.535 :: pre_avgvol20 < 2356216.8
    R1.1.2 [promising] against_gap close->d2 n=1723 mean=53.1bps t=5.0 t_day=2.36/298d hit=0.55 :: or15_pb_delta_prev_dist >= 0.0618
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R4 [failed_validation] against_gap open->eod n=5484 mean=12.2bps t=2.27 t_day=-/-d hit=0.526 | val n=508 -39.3bps :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=1034 mean=-29.5bps t=-2.06 t_day=-1.96/261d hit=0.444 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=2661 mean=-27.6bps t=-5.9 t_day=-2.16/324d hit=0.436 :: gap_pct >= 0.02 and pre_open_above_vah == 1
  R7.1 [pruned] short or15->eod n=2661 mean=7.6bps t=1.62 t_day=0.59/324d hit=0.52 :: (gap_pct >= 0.02 and pre_open_above_vah == 1) and (True)
S1 [pruned] with_gap close->d2 n=1392 mean=-42.8bps t=-3.98 t_day=-2.74/298d hit=0.438 :: day_gap_held == 1 and day_close_pos > 0.7
S2 [failed_validation] against_gap close->d1 n=1392 mean=36.1bps t=4.2 t_day=-/-d hit=0.55 | val n=153 0.1bps :: day_gap_held == 1 and day_close_pos > 0.7
```
