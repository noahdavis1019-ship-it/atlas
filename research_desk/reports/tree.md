# Hypothesis tree

Nodes: 54 · tested in discovery: 54 · slices scanned by `split`: 3716 · expected false 'promising' by chance at t>=2.0: ~86.7 (validation and holdout exist to catch these)

Status counts: failed_validation 13, pruned 38, too_few 3

```
F1 [pruned] against_gap or15->eod n=13648 mean=8.3bps t=2.17 t_day=0.74/370d hit=0.507 :: or15_ret_with_gap < 0
  F1.1 [pruned] against_gap or15->eod n=6447 mean=22.2bps t=3.59 t_day=1.48/353d hit=0.525 :: (or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)
    F1.1.1 [pruned] against_gap or15->d5 n=6447 mean=36.9bps t=2.21 t_day=1.17/353d hit=0.529 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (True)
    F1.1.2 [pruned] against_gap or15->eod n=2229 mean=42.7bps t=4.16 t_day=1.4/285d hit=0.55 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (or15_pb_poc_dist >= 0.0366)
    F1.1.3 [pruned] against_gap or15->eod n=1882 mean=49.3bps t=2.91 t_day=1.35/280d hit=0.563 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and ((gap_pct >= 0.05 or gap_pct <= -0.05))
F2 [pruned] long close->d5 n=15582 mean=-64.8bps t=-6.98 t_day=-1.86/368d hit=0.44 :: gap_dir < 0
  F2.1 [pruned] long close->d5 n=9143 mean=-54.7bps t=-5.71 t_day=-0.97/348d hit=0.444 :: (gap_dir < 0) and (pre_above_ema20 == 0)
  F2.2 [pruned] long close->d1 n=15582 mean=6.3bps t=1.43 t_day=0.32/368d hit=0.489 :: (gap_dir < 0) and (True)
    F2.2.1 [failed_validation] long close->d1 n=902 mean=42.6bps t=4.07 t_day=2.63/217d hit=0.563 | val n=99 22.1bps :: ((gap_dir < 0) and (True)) and (day_delta_ratio < -0.0383)
    F2.2.2 [failed_validation] long close->d1 n=891 mean=49.9bps t=4.93 t_day=3.63/205d hit=0.559 | val n=62 7.3bps :: ((gap_dir < 0) and (True)) and (or15_relvol_prev >= 1.6247 and or15_relvol_prev < 3.9017)
F3 [failed_validation] against_gap or15->d1 n=5726 mean=47.5bps t=4.41 t_day=2.32/346d hit=0.559 | val n=698 10.9bps :: gap_dir > 0
  F3.1 [failed_validation] against_gap or15->d1 n=913 mean=40.5bps t=4.37 t_day=3.08/228d hit=0.584 | val n=107 18.5bps :: (gap_dir > 0) and (pre_prev_range_pct < 0.0232)
  F3.2 [failed_validation] against_gap or15->d1 n=810 mean=52.8bps t=3.71 t_day=2.82/232d hit=0.607 | val n=110 6.9bps :: (gap_dir > 0) and (or15_pb_gap50_dist >= 0.0327)
PB-delta_or15 [pruned] with_gap pb_delta_or15->eods n=11316 mean=-20.5bps t=-7.69 t_day=-2.47/368d hit=0.303 :: True
PB-delta_prev [pruned] with_gap pb_delta_prev->eods n=5550 mean=16.2bps t=4.7 t_day=1.04/351d hit=0.457 :: True
PB-ema9_5m [pruned] with_gap pb_ema9_5m->eods n=14813 mean=-17.5bps t=-6.94 t_day=-1.97/370d hit=0.287 :: True
  PB-ema9_5m.1 [pruned] with_gap pb_ema9_5m->eod n=14813 mean=-21.0bps t=-5.92 t_day=-0.88/370d hit=0.476 :: True
PB-gap50 [pruned] with_gap pb_gap50->eods n=10132 mean=-1.7bps t=-0.69 t_day=-0.18/362d hit=0.405 :: True
  PB-gap50.1 [failed_validation] with_gap pb_gap50->eods n=259 mean=43.7bps t=3.82 t_day=2.53/87d hit=0.544 | val n=17 -74.7bps :: or15_pb_ema9_5m_dist >= 0.0083
PB-or15 [pruned] with_gap pb_or15->eods n=16933 mean=-13.7bps t=-6.81 t_day=-2.4/371d hit=0.343 :: True
PB-pm_ext [pruned] with_gap pb_pm_ext->eods n=5686 mean=-10.4bps t=-2.63 t_day=-1.14/356d hit=0.323 :: True
  PB-pm_ext.1 [pruned] with_gap pb_pm_ext->eod n=5686 mean=-0.9bps t=-0.17 t_day=-0.04/356d hit=0.487 :: True
    PB-pm_ext.1.1 [failed_validation] with_gap pb_pm_ext->eod n=197 mean=69.5bps t=3.79 t_day=2.34/111d hit=0.589 | val n=41 -34.5bps :: pre_dist_hi252 >= -0.07
      PB-pm_ext.1.1.1 [pruned] with_gap pb_pm_ext->eod n=1053 mean=0.3bps t=0.04 t_day=0.02/260d hit=0.503 :: or15_pb_vwap_dist < 0.0034
      PB-pm_ext.1.1.2 [pruned] with_gap pb_pm_ext->eod n=700 mean=-8.0bps t=-0.8 t_day=-0.24/178d hit=0.513 :: pre_h1_ema_spread < 0.0015
    PB-pm_ext.1.2 [pruned] with_gap pb_pm_ext->eod n=2296 mean=29.6bps t=2.83 t_day=1.8/339d hit=0.498 :: pre_above_ema50 == 1
    PB-pm_ext.1.3 [pruned] with_gap pb_pm_ext->eod n=2143 mean=-15.7bps t=-2.48 t_day=-0.98/320d hit=0.475 :: or15_pb_pm_ext_dist < 0.0065
    PB-pm_ext.1.4 [failed_validation] with_gap pb_pm_ext->eod n=1526 mean=46.5bps t=3.22 t_day=2.34/319d hit=0.526 | val n=107 -6.8bps :: pre_pm_vol_ratio >= 0.0277
      PB-pm_ext.1.4.1 [failed_validation] with_gap pb_pm_ext->eod n=109 mean=85.5bps t=3.36 t_day=3.78/81d hit=0.624 | val n=21 -4.0bps :: (pre_pm_vol_ratio >= 0.0277) and (pre_prev_close_pos >= 0.7129)
      PB-pm_ext.1.4.2 [failed_validation] with_gap pb_pm_ext->eod n=205 mean=68.8bps t=3.32 t_day=3.1/140d hit=0.576 | val n=27 -22.7bps :: (pre_pm_vol_ratio >= 0.0277) and (or15_higher_highs_3m >= 2.0)
PB-poc [pruned] with_gap pb_poc->eods n=5743 mean=17.1bps t=4.32 t_day=1.13/350d hit=0.459 :: True
PB-prev_ext [pruned] with_gap pb_prev_ext->eods n=6545 mean=0.4bps t=0.14 t_day=0.04/354d hit=0.412 :: True
PB-va_edge [pruned] with_gap pb_va_edge->eods n=6945 mean=6.5bps t=2.17 t_day=0.52/351d hit=0.445 :: True
PB-vwap [pruned] with_gap pb_vwap->eods n=13178 mean=-20.1bps t=-8.14 t_day=-2.06/369d hit=0.295 :: True
  PB-vwap.1 [pruned] with_gap pb_vwap->eod n=13178 mean=-22.7bps t=-6.25 t_day=-0.91/369d hit=0.474 :: True
    PB-vwap.1.1 [pruned] with_gap pb_vwap->eod n=1657 mean=-12.8bps t=-1.82 t_day=-0.65/298d hit=0.497 :: or15_pb_pm_ext_dist < 0.0065
      PB-vwap.1.1.1 [pruned] with_gap pb_vwap->eod n=3677 mean=-13.3bps t=-2.27 t_day=-1.12/350d hit=0.482 :: or15_ret_with_gap < 0.004
    PB-vwap.1.2 [pruned] with_gap pb_vwap->eod n=2413 mean=2.9bps t=0.65 t_day=0.29/304d hit=0.497 :: pre_atr_pct < 0.027
      PB-vwap.1.2.1 [failed_validation] with_gap pb_vwap->eod n=420 mean=42.5bps t=2.75 t_day=2.55/158d hit=0.557 | val n=63 -59.5bps :: (pre_atr_pct < 0.027) and (pre_open_below_val == 1)
    PB-vwap.1.3 [pruned] against_gap pb_vwap->eod n=13178 mean=2.7bps t=0.75 t_day=0.11/369d hit=0.49 :: True
R0 [pruned] with_gap open->eod n=29024 mean=-22.6bps t=-6.81 t_day=-1.38/373d hit=0.457 :: True
R1 [pruned] with_gap close->d2 n=29024 mean=-25.3bps t=-5.7 t_day=-1.31/373d hit=0.472 :: True
  R1.1 [pruned] against_gap close->d2 n=29024 mean=5.3bps t=1.2 t_day=0.27/373d hit=0.503 :: True
    R1.1.1 [failed_validation] against_gap close->d2 n=1824 mean=27.8bps t=3.77 t_day=2.63/296d hit=0.535 | val n=161 -0.1bps :: pre_avgvol20 < 2356216.8
    R1.1.2 [failed_validation] against_gap close->d2 n=1717 mean=52.4bps t=4.92 t_day=2.32/296d hit=0.549 | val n=204 -18.4bps :: or15_pb_delta_prev_dist >= 0.0618
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R4 [pruned] against_gap open->eod n=29024 mean=2.6bps t=0.79 t_day=0.16/373d hit=0.513 :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=5482 mean=-67.1bps t=-5.12 t_day=-3.48/356d hit=0.426 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=12016 mean=-21.3bps t=-5.43 t_day=-2.18/370d hit=0.447 :: gap_pct >= 0.02 and pre_open_above_vah == 1
  R7.1 [pruned] short or15->eod n=12016 mean=1.3bps t=0.34 t_day=0.13/370d hit=0.51 :: (gap_pct >= 0.02 and pre_open_above_vah == 1) and (True)
S1 [pruned] with_gap close->d2 n=6853 mean=-23.6bps t=-2.89 t_day=-1.64/363d hit=0.452 :: day_gap_held == 1 and day_close_pos > 0.7
S2 [pruned] against_gap close->d1 n=6853 mean=13.0bps t=2.2 t_day=1.04/363d hit=0.528 :: day_gap_held == 1 and day_close_pos > 0.7
```
