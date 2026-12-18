# Hypothesis tree

Nodes: 60 · tested in discovery: 60 · slices scanned by `split`: 3728 · expected false 'promising' by chance at t>=2.0: ~87.1 (validation and holdout exist to catch these)

Status counts: failed_validation 13, holdout_pass 1, parked 2, pruned 41, too_few 3

```
F1 [pruned] against_gap or15->eod n=15694 mean=6.2bps t=1.72 t_day=0.61/374d hit=0.504 :: or15_ret_with_gap < 0
  F1.1 [pruned] against_gap or15->eod n=7424 mean=18.4bps t=3.17 t_day=1.35/371d hit=0.518 :: (or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)
    F1.1.1 [pruned] against_gap or15->d5 n=7424 mean=31.3bps t=1.93 t_day=1.05/371d hit=0.525 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (True)
    F1.1.2 [pruned] against_gap or15->eod n=2478 mean=33.4bps t=3.32 t_day=1.17/320d hit=0.544 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (or15_pb_poc_dist >= 0.0366)
    F1.1.3 [pruned] against_gap or15->eod n=2100 mean=45.6bps t=2.79 t_day=1.36/320d hit=0.559 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and ((gap_pct >= 0.05 or gap_pct <= -0.05))
F2 [pruned] long close->d5 n=17137 mean=-59.7bps t=-6.58 t_day=-1.82/374d hit=0.443 :: gap_dir < 0
  F2.1 [pruned] long close->d5 n=9546 mean=-51.7bps t=-5.47 t_day=-0.95/367d hit=0.446 :: (gap_dir < 0) and (pre_above_ema20 == 0)
  F2.2 [pruned] long close->d1 n=17137 mean=6.9bps t=1.56 t_day=0.39/374d hit=0.488 :: (gap_dir < 0) and (True)
    F2.2.1 [failed_validation] long close->d1 n=902 mean=42.6bps t=4.07 t_day=2.63/217d hit=0.563 | val n=99 22.1bps :: ((gap_dir < 0) and (True)) and (day_delta_ratio < -0.0383)
    F2.2.2 [failed_validation] long close->d1 n=891 mean=49.9bps t=4.93 t_day=3.63/205d hit=0.559 | val n=62 7.3bps :: ((gap_dir < 0) and (True)) and (or15_relvol_prev >= 1.6247 and or15_relvol_prev < 3.9017)
F3 [failed_validation] against_gap or15->d1 n=5726 mean=47.5bps t=4.41 t_day=2.32/346d hit=0.559 | val n=698 10.9bps :: gap_dir > 0
  F3.1 [failed_validation] against_gap or15->d1 n=913 mean=40.5bps t=4.37 t_day=3.08/228d hit=0.584 | val n=107 18.5bps :: (gap_dir > 0) and (pre_prev_range_pct < 0.0232)
  F3.2 [failed_validation] against_gap or15->d1 n=810 mean=52.8bps t=3.71 t_day=2.82/232d hit=0.607 | val n=110 6.9bps :: (gap_dir > 0) and (or15_pb_gap50_dist >= 0.0327)
F5 [holdout_pass] against_gap open->d5 n=5488 mean=121.0bps t=12.26 t_day=5.18/310d hit=0.603 | val n=841 70.1bps :: (gap_dir > 0) and (pre_pm_vol_ratio <= 0.00548)
PB-G5 [parked] against_gap open->d5 n=16471 mean=104.5bps t=10.86 t_day=4.77/374d hit=0.574 :: gap_dir > 0
  PB-G5.1 [pruned] against_gap or15->d5 n=15745 mean=102.6bps t=10.73 t_day=4.14/374d hit=0.573 :: (gap_dir > 0) and (True)
    PB-G5.1.1 [pruned] against_gap or15->d5 n=8566 mean=84.0bps t=6.43 t_day=3.11/372d hit=0.558 :: ((gap_dir > 0) and (True)) and (or15_vs_vwap < 0)
  PB-G5.2 [parked] against_gap pb_vwap->d5 n=6896 mean=117.6bps t=8.39 t_day=3.98/372d hit=0.58 :: (gap_dir > 0) and (True)
    PB-G5.2.1 [pruned] against_gap pb_vwap->d5 n=6399 mean=116.6bps t=7.93 t_day=3.96/370d hit=0.58 :: ((gap_dir > 0) and (True)) and (or15_vs_vwap >= 0)
PB-delta_or15 [pruned] with_gap pb_delta_or15->eods n=13216 mean=-19.4bps t=-7.73 t_day=-2.62/374d hit=0.304 :: True
PB-delta_prev [pruned] with_gap pb_delta_prev->eods n=6163 mean=12.9bps t=3.81 t_day=0.88/373d hit=0.449 :: True
PB-ema9_5m [pruned] with_gap pb_ema9_5m->eods n=17058 mean=-18.4bps t=-7.92 t_day=-2.31/374d hit=0.289 :: True
  PB-ema9_5m.1 [pruned] with_gap pb_ema9_5m->eod n=17058 mean=-20.8bps t=-6.31 t_day=-0.98/374d hit=0.471 :: True
PB-gap50 [pruned] with_gap pb_gap50->eods n=11401 mean=-1.0bps t=-0.41 t_day=-0.12/374d hit=0.404 :: True
  PB-gap50.1 [failed_validation] with_gap pb_gap50->eods n=259 mean=43.7bps t=3.82 t_day=2.53/87d hit=0.544 | val n=17 -74.7bps :: or15_pb_ema9_5m_dist >= 0.0083
PB-or15 [pruned] with_gap pb_or15->eods n=19690 mean=-12.9bps t=-6.72 t_day=-2.52/374d hit=0.346 :: True
PB-pm_ext [pruned] with_gap pb_pm_ext->eods n=6750 mean=-13.3bps t=-3.79 t_day=-1.66/369d hit=0.321 :: True
  PB-pm_ext.1 [pruned] with_gap pb_pm_ext->eod n=6750 mean=-4.9bps t=-1.02 t_day=-0.27/369d hit=0.477 :: True
    PB-pm_ext.1.1 [failed_validation] with_gap pb_pm_ext->eod n=197 mean=69.5bps t=3.79 t_day=2.34/111d hit=0.589 | val n=41 -34.5bps :: pre_dist_hi252 >= -0.07
      PB-pm_ext.1.1.1 [pruned] with_gap pb_pm_ext->eod n=1242 mean=-0.8bps t=-0.1 t_day=-0.06/282d hit=0.502 :: or15_pb_vwap_dist < 0.0034
      PB-pm_ext.1.1.2 [pruned] with_gap pb_pm_ext->eod n=700 mean=-8.0bps t=-0.8 t_day=-0.24/178d hit=0.513 :: pre_h1_ema_spread < 0.0015
    PB-pm_ext.1.2 [pruned] with_gap pb_pm_ext->eod n=2727 mean=20.0bps t=2.06 t_day=1.36/360d hit=0.487 :: pre_above_ema50 == 1
    PB-pm_ext.1.3 [pruned] with_gap pb_pm_ext->eod n=2467 mean=-17.4bps t=-2.91 t_day=-1.22/342d hit=0.47 :: or15_pb_pm_ext_dist < 0.0065
    PB-pm_ext.1.4 [failed_validation] with_gap pb_pm_ext->eod n=1526 mean=46.5bps t=3.22 t_day=2.34/319d hit=0.526 | val n=107 -6.8bps :: pre_pm_vol_ratio >= 0.0277
      PB-pm_ext.1.4.1 [failed_validation] with_gap pb_pm_ext->eod n=109 mean=85.5bps t=3.36 t_day=3.78/81d hit=0.624 | val n=21 -4.0bps :: (pre_pm_vol_ratio >= 0.0277) and (pre_prev_close_pos >= 0.7129)
      PB-pm_ext.1.4.2 [failed_validation] with_gap pb_pm_ext->eod n=205 mean=68.8bps t=3.32 t_day=3.1/140d hit=0.576 | val n=27 -22.7bps :: (pre_pm_vol_ratio >= 0.0277) and (or15_higher_highs_3m >= 2.0)
PB-poc [pruned] with_gap pb_poc->eods n=6349 mean=15.5bps t=3.99 t_day=1.1/371d hit=0.454 :: True
PB-prev_ext [pruned] with_gap pb_prev_ext->eods n=7373 mean=-0.1bps t=-0.04 t_day=-0.01/371d hit=0.411 :: True
PB-va_edge [pruned] with_gap pb_va_edge->eods n=7694 mean=6.6bps t=2.15 t_day=0.58/369d hit=0.44 :: True
PB-vwap [pruned] with_gap pb_vwap->eods n=15226 mean=-21.1bps t=-9.09 t_day=-2.41/374d hit=0.292 :: True
  PB-vwap.1 [pruned] with_gap pb_vwap->eod n=15226 mean=-24.1bps t=-7.11 t_day=-1.09/374d hit=0.465 :: True
    PB-vwap.1.1 [pruned] with_gap pb_vwap->eod n=1899 mean=-11.0bps t=-1.64 t_day=-0.63/326d hit=0.497 :: or15_pb_pm_ext_dist < 0.0065
      PB-vwap.1.1.1 [pruned] with_gap pb_vwap->eod n=4141 mean=-14.6bps t=-2.6 t_day=-1.35/370d hit=0.477 :: or15_ret_with_gap < 0.004
    PB-vwap.1.2 [pruned] with_gap pb_vwap->eod n=2543 mean=1.2bps t=0.27 t_day=0.12/321d hit=0.488 :: pre_atr_pct < 0.027
      PB-vwap.1.2.1 [failed_validation] with_gap pb_vwap->eod n=420 mean=42.5bps t=2.75 t_day=2.55/158d hit=0.557 | val n=63 -59.5bps :: (pre_atr_pct < 0.027) and (pre_open_below_val == 1)
    PB-vwap.1.3 [pruned] against_gap pb_vwap->eod n=15226 mean=4.1bps t=1.2 t_day=0.18/374d hit=0.499 :: True
R0 [pruned] with_gap open->eod n=33608 mean=-21.9bps t=-7.06 t_day=-1.53/374d hit=0.453 :: True
R1 [pruned] with_gap close->d2 n=33608 mean=-27.3bps t=-6.52 t_day=-1.61/374d hit=0.47 :: True
  R1.1 [pruned] against_gap close->d2 n=33608 mean=7.3bps t=1.74 t_day=0.43/374d hit=0.504 :: True
    R1.1.1 [failed_validation] against_gap close->d2 n=1824 mean=27.8bps t=3.77 t_day=2.63/296d hit=0.535 | val n=161 -0.1bps :: pre_avgvol20 < 2356216.8
    R1.1.2 [failed_validation] against_gap close->d2 n=1717 mean=52.4bps t=4.92 t_day=2.32/296d hit=0.549 | val n=204 -18.4bps :: or15_pb_delta_prev_dist >= 0.0618
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R4 [pruned] against_gap open->eod n=33608 mean=1.9bps t=0.6 t_day=0.13/374d hit=0.515 :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=6409 mean=-69.7bps t=-5.66 t_day=-3.75/372d hit=0.42 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=14650 mean=-27.9bps t=-7.89 t_day=-2.45/374d hit=0.431 :: gap_pct >= 0.02 and pre_open_above_vah == 1
  R7.1 [pruned] short or15->eod n=14650 mean=7.9bps t=2.22 t_day=0.69/374d hit=0.525 :: (gap_pct >= 0.02 and pre_open_above_vah == 1) and (True)
S1 [pruned] with_gap close->d2 n=8076 mean=-25.1bps t=-3.28 t_day=-1.94/372d hit=0.454 :: day_gap_held == 1 and day_close_pos > 0.7
S2 [pruned] against_gap close->d1 n=8076 mean=8.5bps t=1.56 t_day=0.75/372d hit=0.516 :: day_gap_held == 1 and day_close_pos > 0.7
```
