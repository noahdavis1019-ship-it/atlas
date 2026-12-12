# Hypothesis tree

Nodes: 54 · tested in discovery: 54 · slices scanned by `split`: 3411 · expected false 'promising' by chance at t>=2.0: ~79.7 (validation and holdout exist to catch these)

Status counts: failed_validation 11, pruned 40, too_few 3

```
F1 [pruned] against_gap or15->eod n=2593 mean=1.5bps t=0.31 t_day=0.16/336d hit=0.504 :: or15_ret_with_gap < 0
  F1.1 [pruned] against_gap or15->eod n=863 mean=16.4bps t=2.07 t_day=1.0/200d hit=0.53 :: (or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)
    F1.1.1 [pruned] against_gap or15->d5 n=863 mean=53.2bps t=2.07 t_day=1.4/200d hit=0.534 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (True)
    F1.1.2 [pruned] against_gap or15->eod n=273 mean=41.5bps t=2.59 t_day=0.95/71d hit=0.557 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (or15_pb_poc_dist >= 0.0366)
    F1.1.3 [pruned] against_gap or15->eod n=199 mean=67.4bps t=3.2 t_day=1.27/55d hit=0.588 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and ((gap_pct >= 0.05 or gap_pct <= -0.05))
F2 [pruned] long close->d5 n=2706 mean=34.4bps t=2.72 t_day=1.09/306d hit=0.496 :: gap_dir < 0
  F2.1 [pruned] long close->d5 n=1559 mean=46.8bps t=2.69 t_day=0.88/224d hit=0.499 :: (gap_dir < 0) and (pre_above_ema20 == 0)
  F2.2 [pruned] long close->d1 n=2706 mean=27.6bps t=4.64 t_day=2.19/306d hit=0.53 :: (gap_dir < 0) and (True)
    F2.2.1 [failed_validation] long close->d1 n=902 mean=42.6bps t=4.07 t_day=2.63/217d hit=0.563 | val n=99 22.1bps :: ((gap_dir < 0) and (True)) and (day_delta_ratio < -0.0383)
    F2.2.2 [failed_validation] long close->d1 n=891 mean=49.9bps t=4.93 t_day=3.63/205d hit=0.559 | val n=62 7.3bps :: ((gap_dir < 0) and (True)) and (or15_relvol_prev >= 1.6247 and or15_relvol_prev < 3.9017)
F3 [pruned] against_gap or15->d1 n=2729 mean=21.8bps t=3.03 t_day=1.51/327d hit=0.557 :: gap_dir > 0
  F3.1 [failed_validation] against_gap or15->d1 n=913 mean=40.5bps t=4.37 t_day=3.08/228d hit=0.584 | val n=107 18.5bps :: (gap_dir > 0) and (pre_prev_range_pct < 0.0232)
  F3.2 [failed_validation] against_gap or15->d1 n=810 mean=52.8bps t=3.71 t_day=2.82/232d hit=0.607 | val n=110 6.9bps :: (gap_dir > 0) and (or15_pb_gap50_dist >= 0.0327)
PB-delta_or15 [pruned] with_gap pb_delta_or15->eods n=2269 mean=-18.2bps t=-5.43 t_day=-2.27/324d hit=0.283 :: True
PB-delta_prev [pruned] with_gap pb_delta_prev->eods n=824 mean=17.6bps t=3.62 t_day=1.02/217d hit=0.458 :: True
PB-ema9_5m [pruned] with_gap pb_ema9_5m->eods n=3063 mean=-19.7bps t=-6.69 t_day=-2.22/335d hit=0.275 :: True
  PB-ema9_5m.1 [pruned] with_gap pb_ema9_5m->eod n=3063 mean=-17.8bps t=-3.77 t_day=-0.93/335d hit=0.471 :: True
PB-gap50 [pruned] with_gap pb_gap50->eods n=1771 mean=8.4bps t=2.58 t_day=1.1/303d hit=0.432 :: True
  PB-gap50.1 [failed_validation] with_gap pb_gap50->eods n=259 mean=43.7bps t=3.82 t_day=2.53/87d hit=0.544 | val n=17 -74.7bps :: or15_pb_ema9_5m_dist >= 0.0083
PB-or15 [pruned] with_gap pb_or15->eods n=3117 mean=-9.0bps t=-3.57 t_day=-1.89/341d hit=0.341 :: True
PB-pm_ext [pruned] with_gap pb_pm_ext->eods n=1228 mean=-7.8bps t=-1.51 t_day=-0.72/263d hit=0.31 :: True
  PB-pm_ext.1 [pruned] with_gap pb_pm_ext->eod n=1229 mean=0.8bps t=0.11 t_day=0.04/263d hit=0.496 :: True
    PB-pm_ext.1.1 [failed_validation] with_gap pb_pm_ext->eod n=197 mean=69.5bps t=3.79 t_day=2.34/111d hit=0.589 | val n=41 -34.5bps :: pre_dist_hi252 >= -0.07
      PB-pm_ext.1.1.1 [pruned] with_gap pb_pm_ext->eod n=266 mean=13.2bps t=1.05 t_day=0.74/127d hit=0.549 :: or15_pb_vwap_dist < 0.0034
      PB-pm_ext.1.1.2 [pruned] with_gap pb_pm_ext->eod n=704 mean=-7.3bps t=-0.73 t_day=-0.22/180d hit=0.513 :: pre_h1_ema_spread < 0.0015
    PB-pm_ext.1.2 [pruned] with_gap pb_pm_ext->eod n=461 mean=36.8bps t=3.0 t_day=1.91/203d hit=0.529 :: pre_above_ema50 == 1
    PB-pm_ext.1.3 [pruned] with_gap pb_pm_ext->eod n=520 mean=6.5bps t=0.56 t_day=0.3/185d hit=0.512 :: or15_pb_pm_ext_dist < 0.0065
    PB-pm_ext.1.4 [pruned] with_gap pb_pm_ext->eod n=333 mean=35.2bps t=1.98 t_day=1.33/190d hit=0.565 :: pre_pm_vol_ratio >= 0.0277
      PB-pm_ext.1.4.1 [failed_validation] with_gap pb_pm_ext->eod n=109 mean=85.5bps t=3.36 t_day=3.78/81d hit=0.624 | val n=21 -4.0bps :: (pre_pm_vol_ratio >= 0.0277) and (pre_prev_close_pos >= 0.7129)
      PB-pm_ext.1.4.2 [failed_validation] with_gap pb_pm_ext->eod n=205 mean=68.8bps t=3.32 t_day=3.1/140d hit=0.576 | val n=27 -22.7bps :: (pre_pm_vol_ratio >= 0.0277) and (or15_higher_highs_3m >= 2.0)
PB-poc [pruned] with_gap pb_poc->eods n=817 mean=17.8bps t=3.63 t_day=0.92/202d hit=0.471 :: True
PB-prev_ext [pruned] with_gap pb_prev_ext->eods n=1127 mean=8.0bps t=1.92 t_day=0.88/247d hit=0.437 :: True
PB-va_edge [pruned] with_gap pb_va_edge->eods n=1074 mean=17.6bps t=4.27 t_day=1.31/230d hit=0.485 :: True
PB-vwap [pruned] with_gap pb_vwap->eods n=2718 mean=-20.6bps t=-6.34 t_day=-2.05/325d hit=0.269 :: True
  PB-vwap.1 [pruned] with_gap pb_vwap->eod n=2718 mean=-20.6bps t=-3.93 t_day=-0.99/325d hit=0.459 :: True
    PB-vwap.1.1 [pruned] with_gap pb_vwap->eod n=431 mean=11.4bps t=0.93 t_day=0.49/166d hit=0.52 :: or15_pb_pm_ext_dist < 0.0065
      PB-vwap.1.1.1 [pruned] with_gap pb_vwap->eod n=759 mean=-21.0bps t=-2.41 t_day=-1.96/226d hit=0.476 :: or15_ret_with_gap < 0.004
    PB-vwap.1.2 [pruned] with_gap pb_vwap->eod n=808 mean=11.2bps t=1.19 t_day=0.99/221d hit=0.493 :: pre_atr_pct < 0.027
      PB-vwap.1.2.1 [failed_validation] with_gap pb_vwap->eod n=420 mean=42.5bps t=2.75 t_day=2.55/158d hit=0.557 | val n=63 -59.5bps :: (pre_atr_pct < 0.027) and (pre_open_below_val == 1)
    PB-vwap.1.3 [pruned] against_gap pb_vwap->eod n=2718 mean=0.6bps t=0.12 t_day=0.03/325d hit=0.5 :: True
R0 [pruned] with_gap open->eod n=5475 mean=-12.9bps t=-2.81 t_day=-0.82/364d hit=0.464 :: True
R1 [pruned] with_gap close->d2 n=5475 mean=-36.5bps t=-6.43 t_day=-2.58/364d hit=0.455 :: True
  R1.1 [pruned] against_gap close->d2 n=5475 mean=16.5bps t=2.9 t_day=1.17/364d hit=0.52 :: True
    R1.1.1 [failed_validation] against_gap close->d2 n=1824 mean=27.8bps t=3.77 t_day=2.63/296d hit=0.535 | val n=161 -0.1bps :: pre_avgvol20 < 2356216.8
    R1.1.2 [failed_validation] against_gap close->d2 n=1717 mean=52.4bps t=4.92 t_day=2.32/296d hit=0.549 | val n=204 -18.4bps :: or15_pb_delta_prev_dist >= 0.0618
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R4 [pruned] against_gap open->eod n=5475 mean=-7.1bps t=-1.56 t_day=-0.45/364d hit=0.499 :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=1034 mean=-29.5bps t=-2.06 t_day=-1.96/261d hit=0.444 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=2660 mean=-27.6bps t=-5.9 t_day=-2.16/324d hit=0.436 :: gap_pct >= 0.02 and pre_open_above_vah == 1
  R7.1 [pruned] short or15->eod n=2660 mean=7.6bps t=1.63 t_day=0.59/324d hit=0.52 :: (gap_pct >= 0.02 and pre_open_above_vah == 1) and (True)
S1 [pruned] with_gap close->d2 n=1387 mean=-43.0bps t=-3.99 t_day=-2.75/296d hit=0.437 :: day_gap_held == 1 and day_close_pos > 0.7
S2 [pruned] against_gap close->d1 n=1387 mean=32.9bps t=4.22 t_day=2.05/296d hit=0.553 :: day_gap_held == 1 and day_close_pos > 0.7
```
