# Hypothesis tree

Nodes: 54 · tested in discovery: 54 · slices scanned by `split`: 3716 · expected false 'promising' by chance at t>=2.0: ~86.7 (validation and holdout exist to catch these)

Status counts: failed_validation 11, pruned 40, too_few 3

```
F1 [pruned] against_gap or15->eod n=2610 mean=0.6bps t=0.12 t_day=0.06/336d hit=0.503 :: or15_ret_with_gap < 0
  F1.1 [pruned] against_gap or15->eod n=869 mean=15.4bps t=1.87 t_day=0.95/203d hit=0.528 :: (or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)
    F1.1.1 [pruned] against_gap or15->d5 n=869 mean=53.0bps t=2.06 t_day=1.36/203d hit=0.534 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (True)
    F1.1.2 [pruned] against_gap or15->eod n=277 mean=35.0bps t=2.13 t_day=0.79/73d hit=0.549 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (or15_pb_poc_dist >= 0.0366)
    F1.1.3 [pruned] against_gap or15->eod n=204 mean=64.9bps t=2.94 t_day=1.29/57d hit=0.583 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and ((gap_pct >= 0.05 or gap_pct <= -0.05))
F2 [pruned] long close->d5 n=2735 mean=36.8bps t=2.83 t_day=1.16/307d hit=0.497 :: gap_dir < 0
  F2.1 [pruned] long close->d5 n=1583 mean=54.4bps t=3.07 t_day=1.0/226d hit=0.5 :: (gap_dir < 0) and (pre_above_ema20 == 0)
  F2.2 [pruned] long close->d1 n=2735 mean=27.9bps t=4.53 t_day=2.19/307d hit=0.53 :: (gap_dir < 0) and (True)
    F2.2.1 [failed_validation] long close->d1 n=902 mean=42.6bps t=4.07 t_day=2.63/217d hit=0.563 | val n=99 22.1bps :: ((gap_dir < 0) and (True)) and (day_delta_ratio < -0.0383)
    F2.2.2 [failed_validation] long close->d1 n=891 mean=49.9bps t=4.93 t_day=3.63/205d hit=0.559 | val n=62 7.3bps :: ((gap_dir < 0) and (True)) and (or15_relvol_prev >= 1.6247 and or15_relvol_prev < 3.9017)
F3 [pruned] against_gap or15->d1 n=2745 mean=24.5bps t=3.38 t_day=1.66/328d hit=0.56 :: gap_dir > 0
  F3.1 [failed_validation] against_gap or15->d1 n=913 mean=40.5bps t=4.37 t_day=3.08/228d hit=0.584 | val n=107 18.5bps :: (gap_dir > 0) and (pre_prev_range_pct < 0.0232)
  F3.2 [failed_validation] against_gap or15->d1 n=810 mean=52.8bps t=3.71 t_day=2.82/232d hit=0.607 | val n=110 6.9bps :: (gap_dir > 0) and (or15_pb_gap50_dist >= 0.0327)
PB-delta_or15 [pruned] with_gap pb_delta_or15->eods n=2289 mean=-18.7bps t=-5.67 t_day=-2.2/326d hit=0.285 :: True
PB-delta_prev [pruned] with_gap pb_delta_prev->eods n=830 mean=18.0bps t=3.72 t_day=1.05/217d hit=0.459 :: True
PB-ema9_5m [pruned] with_gap pb_ema9_5m->eods n=3088 mean=-18.7bps t=-6.29 t_day=-2.0/335d hit=0.277 :: True
  PB-ema9_5m.1 [pruned] with_gap pb_ema9_5m->eod n=3088 mean=-16.8bps t=-3.57 t_day=-0.86/335d hit=0.473 :: True
PB-gap50 [pruned] with_gap pb_gap50->eods n=1786 mean=8.9bps t=2.71 t_day=1.16/303d hit=0.432 :: True
  PB-gap50.1 [failed_validation] with_gap pb_gap50->eods n=259 mean=43.7bps t=3.82 t_day=2.53/87d hit=0.544 | val n=17 -74.7bps :: or15_pb_ema9_5m_dist >= 0.0083
PB-or15 [pruned] with_gap pb_or15->eods n=3140 mean=-9.7bps t=-3.83 t_day=-2.0/341d hit=0.34 :: True
PB-pm_ext [pruned] with_gap pb_pm_ext->eods n=1235 mean=-9.2bps t=-1.83 t_day=-0.8/264d hit=0.311 :: True
  PB-pm_ext.1 [pruned] with_gap pb_pm_ext->eod n=1235 mean=-0.4bps t=-0.05 t_day=-0.02/264d hit=0.496 :: True
    PB-pm_ext.1.1 [failed_validation] with_gap pb_pm_ext->eod n=197 mean=69.5bps t=3.79 t_day=2.34/111d hit=0.589 | val n=41 -34.5bps :: pre_dist_hi252 >= -0.07
      PB-pm_ext.1.1.1 [pruned] with_gap pb_pm_ext->eod n=268 mean=9.9bps t=0.82 t_day=0.57/127d hit=0.549 :: or15_pb_vwap_dist < 0.0034
      PB-pm_ext.1.1.2 [pruned] with_gap pb_pm_ext->eod n=696 mean=-10.7bps t=-1.09 t_day=-0.31/178d hit=0.513 :: pre_h1_ema_spread < 0.0015
    PB-pm_ext.1.2 [pruned] with_gap pb_pm_ext->eod n=461 mean=38.0bps t=3.1 t_day=1.95/200d hit=0.531 :: pre_above_ema50 == 1
    PB-pm_ext.1.3 [pruned] with_gap pb_pm_ext->eod n=519 mean=6.0bps t=0.53 t_day=0.28/183d hit=0.514 :: or15_pb_pm_ext_dist < 0.0065
    PB-pm_ext.1.4 [pruned] with_gap pb_pm_ext->eod n=332 mean=34.6bps t=1.94 t_day=1.3/191d hit=0.563 :: pre_pm_vol_ratio >= 0.0277
      PB-pm_ext.1.4.1 [failed_validation] with_gap pb_pm_ext->eod n=109 mean=85.5bps t=3.36 t_day=3.78/81d hit=0.624 | val n=21 -4.0bps :: (pre_pm_vol_ratio >= 0.0277) and (pre_prev_close_pos >= 0.7129)
      PB-pm_ext.1.4.2 [failed_validation] with_gap pb_pm_ext->eod n=205 mean=68.8bps t=3.32 t_day=3.1/140d hit=0.576 | val n=27 -22.7bps :: (pre_pm_vol_ratio >= 0.0277) and (or15_higher_highs_3m >= 2.0)
PB-poc [pruned] with_gap pb_poc->eods n=824 mean=17.9bps t=3.68 t_day=0.93/203d hit=0.473 :: True
PB-prev_ext [pruned] with_gap pb_prev_ext->eods n=1133 mean=8.8bps t=2.1 t_day=0.98/249d hit=0.438 :: True
PB-va_edge [pruned] with_gap pb_va_edge->eods n=1081 mean=17.1bps t=4.15 t_day=1.27/232d hit=0.484 :: True
PB-vwap [pruned] with_gap pb_vwap->eods n=2735 mean=-20.9bps t=-6.51 t_day=-2.01/325d hit=0.269 :: True
  PB-vwap.1 [pruned] with_gap pb_vwap->eod n=2735 mean=-20.9bps t=-4.02 t_day=-0.98/325d hit=0.46 :: True
    PB-vwap.1.1 [pruned] with_gap pb_vwap->eod n=428 mean=9.0bps t=0.74 t_day=0.38/164d hit=0.521 :: or15_pb_pm_ext_dist < 0.0065
      PB-vwap.1.1.1 [pruned] with_gap pb_vwap->eod n=762 mean=-21.0bps t=-2.44 t_day=-1.91/226d hit=0.478 :: or15_ret_with_gap < 0.004
    PB-vwap.1.2 [pruned] with_gap pb_vwap->eod n=811 mean=10.7bps t=1.13 t_day=0.94/223d hit=0.492 :: pre_atr_pct < 0.027
      PB-vwap.1.2.1 [failed_validation] with_gap pb_vwap->eod n=420 mean=42.5bps t=2.75 t_day=2.55/158d hit=0.557 | val n=63 -59.5bps :: (pre_atr_pct < 0.027) and (pre_open_below_val == 1)
    PB-vwap.1.3 [pruned] against_gap pb_vwap->eod n=2735 mean=0.9bps t=0.18 t_day=0.04/325d hit=0.499 :: True
R0 [pruned] with_gap open->eod n=5517 mean=-12.1bps t=-2.6 t_day=-0.76/364d hit=0.465 :: True
R1 [pruned] with_gap close->d2 n=5517 mean=-36.7bps t=-6.32 t_day=-2.61/364d hit=0.455 :: True
  R1.1 [pruned] against_gap close->d2 n=5517 mean=16.7bps t=2.87 t_day=1.19/364d hit=0.52 :: True
    R1.1.1 [failed_validation] against_gap close->d2 n=1824 mean=27.8bps t=3.77 t_day=2.63/296d hit=0.535 | val n=161 -0.1bps :: pre_avgvol20 < 2356216.8
    R1.1.2 [failed_validation] against_gap close->d2 n=1717 mean=52.4bps t=4.92 t_day=2.32/296d hit=0.549 | val n=204 -18.4bps :: or15_pb_delta_prev_dist >= 0.0618
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R4 [pruned] against_gap open->eod n=5517 mean=-7.9bps t=-1.71 t_day=-0.5/364d hit=0.498 :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=1033 mean=-30.8bps t=-2.14 t_day=-2.02/260d hit=0.441 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=2675 mean=-27.8bps t=-5.97 t_day=-2.15/325d hit=0.436 :: gap_pct >= 0.02 and pre_open_above_vah == 1
  R7.1 [pruned] short or15->eod n=2675 mean=7.8bps t=1.68 t_day=0.6/325d hit=0.52 :: (gap_pct >= 0.02 and pre_open_above_vah == 1) and (True)
S1 [pruned] with_gap close->d2 n=1391 mean=-44.4bps t=-4.09 t_day=-2.78/295d hit=0.436 :: day_gap_held == 1 and day_close_pos > 0.7
S2 [pruned] against_gap close->d1 n=1391 mean=34.8bps t=4.42 t_day=2.15/295d hit=0.554 :: day_gap_held == 1 and day_close_pos > 0.7
```
