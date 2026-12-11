# Hypothesis tree

Nodes: 48 · tested in discovery: 48 · slices scanned by `split`: 2933 · expected false 'promising' by chance at t>=2.0: ~68.6 (validation and holdout exist to catch these)

Status counts: failed_validation 9, pruned 34, too_few 3, validated 2

```
F1 [pruned] against_gap or15->eod n=2593 mean=1.6bps t=0.34 t_day=0.18/336d hit=0.504 :: or15_ret_with_gap < 0
  F1.1 [pruned] against_gap or15->eod n=865 mean=16.3bps t=2.06 t_day=0.99/200d hit=0.529 :: (or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)
    F1.1.1 [pruned] against_gap or15->d5 n=865 mean=53.2bps t=2.07 t_day=1.4/200d hit=0.534 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (True)
    F1.1.2 [pruned] against_gap or15->eod n=273 mean=41.5bps t=2.59 t_day=0.95/71d hit=0.557 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (or15_pb_poc_dist >= 0.0366)
    F1.1.3 [pruned] against_gap or15->eod n=199 mean=67.4bps t=3.2 t_day=1.27/55d hit=0.588 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and ((gap_pct >= 0.05 or gap_pct <= -0.05))
F2 [validated] long close->d5 n=2714 mean=165.4bps t=11.59 t_day=-/-d hit=0.59 | val n=237 71.9bps :: gap_dir < 0
  F2.1 [validated] long close->d5 n=1559 mean=240.4bps t=12.26 t_day=-/-d hit=0.639 | val n=77 157.5bps :: (gap_dir < 0) and (pre_above_ema20 == 0)
  F2.2 [pruned] long close->d1 n=2707 mean=27.6bps t=4.65 t_day=2.19/306d hit=0.53 :: (gap_dir < 0) and (True)
    F2.2.1 [failed_validation] long close->d1 n=902 mean=42.6bps t=4.07 t_day=2.63/217d hit=0.563 | val n=99 22.1bps :: ((gap_dir < 0) and (True)) and (day_delta_ratio < -0.0383)
    F2.2.2 [failed_validation] long close->d1 n=891 mean=49.9bps t=4.93 t_day=3.63/205d hit=0.559 | val n=62 7.3bps :: ((gap_dir < 0) and (True)) and (or15_relvol_prev >= 1.6247 and or15_relvol_prev < 3.9017)
PB-delta_or15 [pruned] with_gap pb_delta_or15->eods n=2270 mean=-18.2bps t=-5.43 t_day=-2.28/324d hit=0.283 :: True
PB-delta_prev [pruned] with_gap pb_delta_prev->eods n=825 mean=17.5bps t=3.61 t_day=1.01/217d hit=0.457 :: True
PB-ema9_5m [pruned] with_gap pb_ema9_5m->eods n=3064 mean=-19.7bps t=-6.68 t_day=-2.21/335d hit=0.275 :: True
  PB-ema9_5m.1 [pruned] with_gap pb_ema9_5m->eod n=3064 mean=-17.7bps t=-3.76 t_day=-0.93/335d hit=0.472 :: True
PB-gap50 [pruned] with_gap pb_gap50->eods n=1770 mean=8.5bps t=2.59 t_day=1.11/303d hit=0.432 :: True
PB-or15 [pruned] with_gap pb_or15->eods n=3118 mean=-9.0bps t=-3.57 t_day=-1.89/341d hit=0.342 :: True
PB-pm_ext [pruned] with_gap pb_pm_ext->eods n=1228 mean=-7.8bps t=-1.51 t_day=-0.72/263d hit=0.31 :: True
  PB-pm_ext.1 [pruned] with_gap pb_pm_ext->eod n=1229 mean=0.8bps t=0.11 t_day=0.04/263d hit=0.496 :: True
    PB-pm_ext.1.1 [failed_validation] with_gap pb_pm_ext->eod n=198 mean=75.1bps t=4.0 t_day=-/-d hit=0.576 | val n=41 -34.5bps :: pre_dist_hi252 >= -0.07
      PB-pm_ext.1.1.1 [pruned] with_gap pb_pm_ext->eod n=266 mean=13.2bps t=1.05 t_day=0.74/127d hit=0.549 :: or15_pb_vwap_dist < 0.0034
      PB-pm_ext.1.1.2 [pruned] with_gap pb_pm_ext->eod n=704 mean=-7.3bps t=-0.73 t_day=-0.22/180d hit=0.513 :: pre_h1_ema_spread < 0.0015
    PB-pm_ext.1.2 [failed_validation] with_gap pb_pm_ext->eod n=463 mean=36.8bps t=2.8 t_day=-/-d hit=0.551 | val n=85 -9.4bps :: pre_above_ema50 == 1
    PB-pm_ext.1.3 [pruned] with_gap pb_pm_ext->eod n=520 mean=6.5bps t=0.56 t_day=0.3/185d hit=0.512 :: or15_pb_pm_ext_dist < 0.0065
    PB-pm_ext.1.4 [pruned] with_gap pb_pm_ext->eod n=333 mean=35.2bps t=1.98 t_day=1.33/190d hit=0.565 :: pre_pm_vol_ratio >= 0.0277
PB-poc [pruned] with_gap pb_poc->eods n=817 mean=17.8bps t=3.63 t_day=0.92/202d hit=0.471 :: True
PB-prev_ext [pruned] with_gap pb_prev_ext->eods n=1127 mean=8.0bps t=1.92 t_day=0.88/247d hit=0.437 :: True
PB-va_edge [pruned] with_gap pb_va_edge->eods n=1074 mean=17.6bps t=4.27 t_day=1.31/230d hit=0.485 :: True
PB-vwap [pruned] with_gap pb_vwap->eods n=2719 mean=-20.6bps t=-6.33 t_day=-2.05/325d hit=0.269 :: True
  PB-vwap.1 [pruned] with_gap pb_vwap->eod n=2719 mean=-20.6bps t=-3.93 t_day=-0.99/325d hit=0.459 :: True
    PB-vwap.1.1 [pruned] with_gap pb_vwap->eod n=431 mean=11.4bps t=0.93 t_day=0.49/166d hit=0.52 :: or15_pb_pm_ext_dist < 0.0065
      PB-vwap.1.1.1 [pruned] with_gap pb_vwap->eod n=759 mean=-20.6bps t=-2.36 t_day=-1.91/227d hit=0.477 :: or15_ret_with_gap < 0.004
    PB-vwap.1.2 [pruned] with_gap pb_vwap->eod n=808 mean=11.2bps t=1.19 t_day=0.99/221d hit=0.493 :: pre_atr_pct < 0.027
      PB-vwap.1.2.1 [failed_validation] with_gap pb_vwap->eod n=420 mean=42.5bps t=2.75 t_day=2.55/158d hit=0.557 | val n=63 -59.5bps :: (pre_atr_pct < 0.027) and (pre_open_below_val == 1)
    PB-vwap.1.3 [pruned] against_gap pb_vwap->eod n=2719 mean=0.6bps t=0.11 t_day=0.03/325d hit=0.5 :: True
R0 [pruned] with_gap open->eod n=5477 mean=-12.8bps t=-2.79 t_day=-0.81/364d hit=0.463 :: True
R1 [pruned] with_gap close->d2 n=5477 mean=-36.4bps t=-6.43 t_day=-2.58/364d hit=0.455 :: True
  R1.1 [pruned] against_gap close->d2 n=5477 mean=16.4bps t=2.9 t_day=1.16/364d hit=0.52 :: True
    R1.1.1 [failed_validation] against_gap close->d2 n=1824 mean=27.8bps t=3.77 t_day=2.63/296d hit=0.535 | val n=161 -0.1bps :: pre_avgvol20 < 2356216.8
    R1.1.2 [failed_validation] against_gap close->d2 n=1717 mean=52.4bps t=4.92 t_day=2.32/296d hit=0.549 | val n=204 -18.4bps :: or15_pb_delta_prev_dist >= 0.0618
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R4 [failed_validation] against_gap open->eod n=5484 mean=12.2bps t=2.27 t_day=-/-d hit=0.526 | val n=508 -39.3bps :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=1034 mean=-29.5bps t=-2.06 t_day=-1.96/261d hit=0.444 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=2661 mean=-27.6bps t=-5.9 t_day=-2.16/324d hit=0.436 :: gap_pct >= 0.02 and pre_open_above_vah == 1
  R7.1 [pruned] short or15->eod n=2661 mean=7.6bps t=1.62 t_day=0.59/324d hit=0.52 :: (gap_pct >= 0.02 and pre_open_above_vah == 1) and (True)
S1 [pruned] with_gap close->d2 n=1389 mean=-42.9bps t=-3.98 t_day=-2.74/296d hit=0.437 :: day_gap_held == 1 and day_close_pos > 0.7
S2 [failed_validation] against_gap close->d1 n=1392 mean=36.1bps t=4.2 t_day=-/-d hit=0.55 | val n=153 0.1bps :: day_gap_held == 1 and day_close_pos > 0.7
```
