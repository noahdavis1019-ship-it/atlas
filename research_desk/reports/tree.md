# Hypothesis tree

Nodes: 54 · tested in discovery: 54 · slices scanned by `split`: 3716 · expected false 'promising' by chance at t>=2.0: ~86.7 (validation and holdout exist to catch these)

Status counts: failed_validation 11, pruned 40, too_few 3

```
F1 [pruned] against_gap or15->eod n=2579 mean=1.6bps t=0.34 t_day=0.18/336d hit=0.505 :: or15_ret_with_gap < 0
  F1.1 [pruned] against_gap or15->eod n=859 mean=17.5bps t=2.21 t_day=1.05/199d hit=0.531 :: (or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)
    F1.1.1 [pruned] against_gap or15->d5 n=859 mean=54.9bps t=2.13 t_day=1.44/199d hit=0.534 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (True)
    F1.1.2 [pruned] against_gap or15->eod n=273 mean=41.5bps t=2.59 t_day=0.95/71d hit=0.557 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (or15_pb_poc_dist >= 0.0366)
    F1.1.3 [pruned] against_gap or15->eod n=199 mean=67.4bps t=3.2 t_day=1.27/55d hit=0.588 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and ((gap_pct >= 0.05 or gap_pct <= -0.05))
F2 [pruned] long close->d5 n=2693 mean=35.6bps t=2.81 t_day=1.12/306d hit=0.496 :: gap_dir < 0
  F2.1 [pruned] long close->d5 n=1551 mean=47.6bps t=2.72 t_day=0.89/224d hit=0.499 :: (gap_dir < 0) and (pre_above_ema20 == 0)
  F2.2 [pruned] long close->d1 n=2693 mean=27.8bps t=4.66 t_day=2.19/306d hit=0.531 :: (gap_dir < 0) and (True)
    F2.2.1 [failed_validation] long close->d1 n=902 mean=42.6bps t=4.07 t_day=2.63/217d hit=0.563 | val n=99 22.1bps :: ((gap_dir < 0) and (True)) and (day_delta_ratio < -0.0383)
    F2.2.2 [failed_validation] long close->d1 n=891 mean=49.9bps t=4.93 t_day=3.63/205d hit=0.559 | val n=62 7.3bps :: ((gap_dir < 0) and (True)) and (or15_relvol_prev >= 1.6247 and or15_relvol_prev < 3.9017)
F3 [pruned] against_gap or15->d1 n=2714 mean=22.7bps t=3.15 t_day=1.57/327d hit=0.559 :: gap_dir > 0
  F3.1 [failed_validation] against_gap or15->d1 n=913 mean=40.5bps t=4.37 t_day=3.08/228d hit=0.584 | val n=107 18.5bps :: (gap_dir > 0) and (pre_prev_range_pct < 0.0232)
  F3.2 [failed_validation] against_gap or15->d1 n=810 mean=52.8bps t=3.71 t_day=2.82/232d hit=0.607 | val n=110 6.9bps :: (gap_dir > 0) and (or15_pb_gap50_dist >= 0.0327)
PB-delta_or15 [pruned] with_gap pb_delta_or15->eods n=2257 mean=-19.1bps t=-5.78 t_day=-2.27/324d hit=0.283 :: True
PB-delta_prev [pruned] with_gap pb_delta_prev->eods n=821 mean=17.8bps t=3.67 t_day=1.03/217d hit=0.458 :: True
PB-ema9_5m [pruned] with_gap pb_ema9_5m->eods n=3052 mean=-19.9bps t=-6.8 t_day=-2.16/335d hit=0.275 :: True
  PB-ema9_5m.1 [pruned] with_gap pb_ema9_5m->eod n=3052 mean=-17.9bps t=-3.8 t_day=-0.92/335d hit=0.472 :: True
PB-gap50 [pruned] with_gap pb_gap50->eods n=1764 mean=8.4bps t=2.56 t_day=1.09/302d hit=0.431 :: True
  PB-gap50.1 [failed_validation] with_gap pb_gap50->eods n=259 mean=43.7bps t=3.82 t_day=2.53/87d hit=0.544 | val n=17 -74.7bps :: or15_pb_ema9_5m_dist >= 0.0083
PB-or15 [pruned] with_gap pb_or15->eods n=3102 mean=-9.4bps t=-3.75 t_day=-1.97/341d hit=0.34 :: True
PB-pm_ext [pruned] with_gap pb_pm_ext->eods n=1218 mean=-9.2bps t=-1.81 t_day=-0.79/261d hit=0.31 :: True
  PB-pm_ext.1 [pruned] with_gap pb_pm_ext->eod n=1218 mean=-0.7bps t=-0.09 t_day=-0.03/261d hit=0.496 :: True
    PB-pm_ext.1.1 [failed_validation] with_gap pb_pm_ext->eod n=197 mean=69.5bps t=3.79 t_day=2.34/111d hit=0.589 | val n=41 -34.5bps :: pre_dist_hi252 >= -0.07
      PB-pm_ext.1.1.1 [pruned] with_gap pb_pm_ext->eod n=265 mean=9.8bps t=0.81 t_day=0.56/127d hit=0.547 :: or15_pb_vwap_dist < 0.0034
      PB-pm_ext.1.1.2 [pruned] with_gap pb_pm_ext->eod n=696 mean=-10.7bps t=-1.09 t_day=-0.31/178d hit=0.513 :: pre_h1_ema_spread < 0.0015
    PB-pm_ext.1.2 [pruned] with_gap pb_pm_ext->eod n=457 mean=37.7bps t=3.06 t_day=1.94/199d hit=0.532 :: pre_above_ema50 == 1
    PB-pm_ext.1.3 [pruned] with_gap pb_pm_ext->eod n=515 mean=5.3bps t=0.47 t_day=0.25/183d hit=0.513 :: or15_pb_pm_ext_dist < 0.0065
    PB-pm_ext.1.4 [pruned] with_gap pb_pm_ext->eod n=331 mean=34.8bps t=1.95 t_day=1.31/190d hit=0.565 :: pre_pm_vol_ratio >= 0.0277
      PB-pm_ext.1.4.1 [failed_validation] with_gap pb_pm_ext->eod n=109 mean=85.5bps t=3.36 t_day=3.78/81d hit=0.624 | val n=21 -4.0bps :: (pre_pm_vol_ratio >= 0.0277) and (pre_prev_close_pos >= 0.7129)
      PB-pm_ext.1.4.2 [failed_validation] with_gap pb_pm_ext->eod n=205 mean=68.8bps t=3.32 t_day=3.1/140d hit=0.576 | val n=27 -22.7bps :: (pre_pm_vol_ratio >= 0.0277) and (or15_higher_highs_3m >= 2.0)
PB-poc [pruned] with_gap pb_poc->eods n=815 mean=18.0bps t=3.68 t_day=0.93/202d hit=0.472 :: True
PB-prev_ext [pruned] with_gap pb_prev_ext->eods n=1122 mean=8.1bps t=1.96 t_day=0.9/247d hit=0.438 :: True
PB-va_edge [pruned] with_gap pb_va_edge->eods n=1071 mean=17.4bps t=4.21 t_day=1.29/230d hit=0.485 :: True
PB-vwap [pruned] with_gap pb_vwap->eods n=2704 mean=-21.1bps t=-6.57 t_day=-2.05/325d hit=0.269 :: True
  PB-vwap.1 [pruned] with_gap pb_vwap->eod n=2704 mean=-21.2bps t=-4.04 t_day=-0.99/325d hit=0.46 :: True
    PB-vwap.1.1 [pruned] with_gap pb_vwap->eod n=427 mean=8.9bps t=0.73 t_day=0.37/164d hit=0.52 :: or15_pb_pm_ext_dist < 0.0065
      PB-vwap.1.1.1 [pruned] with_gap pb_vwap->eod n=754 mean=-22.0bps t=-2.54 t_day=-2.03/225d hit=0.476 :: or15_ret_with_gap < 0.004
    PB-vwap.1.2 [pruned] with_gap pb_vwap->eod n=804 mean=11.3bps t=1.2 t_day=0.99/221d hit=0.494 :: pre_atr_pct < 0.027
      PB-vwap.1.2.1 [failed_validation] with_gap pb_vwap->eod n=420 mean=42.5bps t=2.75 t_day=2.55/158d hit=0.557 | val n=63 -59.5bps :: (pre_atr_pct < 0.027) and (pre_open_below_val == 1)
    PB-vwap.1.3 [pruned] against_gap pb_vwap->eod n=2704 mean=1.2bps t=0.22 t_day=0.05/325d hit=0.5 :: True
R0 [pruned] with_gap open->eod n=5443 mean=-13.3bps t=-2.91 t_day=-0.84/364d hit=0.464 :: True
R1 [pruned] with_gap close->d2 n=5443 mean=-36.3bps t=-6.38 t_day=-2.56/364d hit=0.455 :: True
  R1.1 [pruned] against_gap close->d2 n=5443 mean=16.3bps t=2.86 t_day=1.15/364d hit=0.52 :: True
    R1.1.1 [failed_validation] against_gap close->d2 n=1824 mean=27.8bps t=3.77 t_day=2.63/296d hit=0.535 | val n=161 -0.1bps :: pre_avgvol20 < 2356216.8
    R1.1.2 [failed_validation] against_gap close->d2 n=1717 mean=52.4bps t=4.92 t_day=2.32/296d hit=0.549 | val n=204 -18.4bps :: or15_pb_delta_prev_dist >= 0.0618
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R4 [pruned] against_gap open->eod n=5443 mean=-6.7bps t=-1.45 t_day=-0.42/364d hit=0.499 :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=1026 mean=-30.3bps t=-2.1 t_day=-1.99/259d hit=0.442 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=2645 mean=-27.5bps t=-5.87 t_day=-2.13/324d hit=0.436 :: gap_pct >= 0.02 and pre_open_above_vah == 1
  R7.1 [pruned] short or15->eod n=2645 mean=7.5bps t=1.59 t_day=0.58/324d hit=0.52 :: (gap_pct >= 0.02 and pre_open_above_vah == 1) and (True)
S1 [pruned] with_gap close->d2 n=1377 mean=-43.1bps t=-3.98 t_day=-2.7/295d hit=0.437 :: day_gap_held == 1 and day_close_pos > 0.7
S2 [pruned] against_gap close->d1 n=1377 mean=33.3bps t=4.25 t_day=2.05/295d hit=0.553 :: day_gap_held == 1 and day_close_pos > 0.7
```
