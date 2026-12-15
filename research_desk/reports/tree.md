# Hypothesis tree

Nodes: 54 · tested in discovery: 54 · slices scanned by `split`: 3716 · expected false 'promising' by chance at t>=2.0: ~86.7 (validation and holdout exist to catch these)

Status counts: failed_validation 13, pruned 38, too_few 3

```
F1 [pruned] against_gap or15->eod n=11437 mean=1.7bps t=0.4 t_day=0.14/363d hit=0.502 :: or15_ret_with_gap < 0
  F1.1 [pruned] against_gap or15->eod n=4934 mean=15.7bps t=2.07 t_day=0.85/341d hit=0.519 :: (or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)
    F1.1.1 [pruned] against_gap or15->d5 n=4934 mean=56.0bps t=2.75 t_day=1.93/341d hit=0.531 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (True)
    F1.1.2 [pruned] against_gap or15->eod n=1654 mean=44.1bps t=3.44 t_day=1.18/271d hit=0.559 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (or15_pb_poc_dist >= 0.0366)
    F1.1.3 [pruned] against_gap or15->eod n=1473 mean=48.1bps t=2.36 t_day=1.09/267d hit=0.572 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and ((gap_pct >= 0.05 or gap_pct <= -0.05))
F2 [pruned] long close->d5 n=11370 mean=-48.9bps t=-4.25 t_day=-1.81/366d hit=0.451 :: gap_dir < 0
  F2.1 [pruned] long close->d5 n=5702 mean=-19.5bps t=-1.54 t_day=-0.5/342d hit=0.471 :: (gap_dir < 0) and (pre_above_ema20 == 0)
  F2.2 [pruned] long close->d1 n=11370 mean=12.0bps t=2.2 t_day=0.92/366d hit=0.498 :: (gap_dir < 0) and (True)
    F2.2.1 [failed_validation] long close->d1 n=902 mean=42.6bps t=4.07 t_day=2.63/217d hit=0.563 | val n=99 22.1bps :: ((gap_dir < 0) and (True)) and (day_delta_ratio < -0.0383)
    F2.2.2 [failed_validation] long close->d1 n=891 mean=49.9bps t=4.93 t_day=3.63/205d hit=0.559 | val n=62 7.3bps :: ((gap_dir < 0) and (True)) and (or15_relvol_prev >= 1.6247 and or15_relvol_prev < 3.9017)
F3 [failed_validation] against_gap or15->d1 n=5726 mean=47.5bps t=4.41 t_day=2.32/346d hit=0.559 | val n=698 10.9bps :: gap_dir > 0
  F3.1 [failed_validation] against_gap or15->d1 n=913 mean=40.5bps t=4.37 t_day=3.08/228d hit=0.584 | val n=107 18.5bps :: (gap_dir > 0) and (pre_prev_range_pct < 0.0232)
  F3.2 [failed_validation] against_gap or15->d1 n=810 mean=52.8bps t=3.71 t_day=2.82/232d hit=0.607 | val n=110 6.9bps :: (gap_dir > 0) and (or15_pb_gap50_dist >= 0.0327)
PB-delta_or15 [pruned] with_gap pb_delta_or15->eods n=8560 mean=-16.5bps t=-5.62 t_day=-3.12/366d hit=0.29 :: True
PB-delta_prev [pruned] with_gap pb_delta_prev->eods n=3626 mean=2.4bps t=0.51 t_day=0.31/343d hit=0.387 :: True
PB-ema9_5m [pruned] with_gap pb_ema9_5m->eods n=10987 mean=-9.4bps t=-3.07 t_day=-1.7/368d hit=0.284 :: True
  PB-ema9_5m.1 [pruned] with_gap pb_ema9_5m->eod n=10987 mean=-7.8bps t=-1.83 t_day=-0.66/368d hit=0.479 :: True
PB-gap50 [pruned] with_gap pb_gap50->eods n=7561 mean=-3.3bps t=-1.05 t_day=-0.54/357d hit=0.377 :: True
  PB-gap50.1 [failed_validation] with_gap pb_gap50->eods n=259 mean=43.7bps t=3.82 t_day=2.53/87d hit=0.544 | val n=17 -74.7bps :: or15_pb_ema9_5m_dist >= 0.0083
PB-or15 [pruned] with_gap pb_or15->eods n=13479 mean=-10.5bps t=-4.42 t_day=-2.38/367d hit=0.333 :: True
PB-pm_ext [pruned] with_gap pb_pm_ext->eods n=4474 mean=-5.5bps t=-1.17 t_day=-0.83/351d hit=0.307 :: True
  PB-pm_ext.1 [pruned] with_gap pb_pm_ext->eod n=4474 mean=8.0bps t=1.29 t_day=0.57/351d hit=0.479 :: True
    PB-pm_ext.1.1 [failed_validation] with_gap pb_pm_ext->eod n=197 mean=69.5bps t=3.79 t_day=2.34/111d hit=0.589 | val n=41 -34.5bps :: pre_dist_hi252 >= -0.07
      PB-pm_ext.1.1.1 [pruned] with_gap pb_pm_ext->eod n=879 mean=-0.6bps t=-0.07 t_day=-0.04/254d hit=0.504 :: or15_pb_vwap_dist < 0.0034
      PB-pm_ext.1.1.2 [pruned] with_gap pb_pm_ext->eod n=700 mean=-8.0bps t=-0.8 t_day=-0.24/178d hit=0.513 :: pre_h1_ema_spread < 0.0015
    PB-pm_ext.1.2 [pruned] with_gap pb_pm_ext->eod n=2164 mean=32.8bps t=3.06 t_day=1.9/326d hit=0.501 :: pre_above_ema50 == 1
    PB-pm_ext.1.3 [pruned] with_gap pb_pm_ext->eod n=1776 mean=-7.4bps t=-1.08 t_day=-0.57/313d hit=0.476 :: or15_pb_pm_ext_dist < 0.0065
    PB-pm_ext.1.4 [failed_validation] with_gap pb_pm_ext->eod n=1526 mean=46.5bps t=3.22 t_day=2.34/319d hit=0.526 | val n=107 -6.8bps :: pre_pm_vol_ratio >= 0.0277
      PB-pm_ext.1.4.1 [failed_validation] with_gap pb_pm_ext->eod n=109 mean=85.5bps t=3.36 t_day=3.78/81d hit=0.624 | val n=21 -4.0bps :: (pre_pm_vol_ratio >= 0.0277) and (pre_prev_close_pos >= 0.7129)
      PB-pm_ext.1.4.2 [failed_validation] with_gap pb_pm_ext->eod n=205 mean=68.8bps t=3.32 t_day=3.1/140d hit=0.576 | val n=27 -22.7bps :: (pre_pm_vol_ratio >= 0.0277) and (or15_higher_highs_3m >= 2.0)
PB-poc [pruned] with_gap pb_poc->eods n=3687 mean=3.6bps t=0.63 t_day=0.41/343d hit=0.389 :: True
PB-prev_ext [pruned] with_gap pb_prev_ext->eods n=4923 mean=-2.9bps t=-0.79 t_day=-0.43/348d hit=0.377 :: True
PB-va_edge [pruned] with_gap pb_va_edge->eods n=4623 mean=-1.9bps t=-0.47 t_day=-0.26/342d hit=0.39 :: True
PB-vwap [pruned] with_gap pb_vwap->eods n=9780 mean=-15.1bps t=-5.2 t_day=-2.5/366d hit=0.283 :: True
  PB-vwap.1 [pruned] with_gap pb_vwap->eod n=9780 mean=-12.0bps t=-2.81 t_day=-0.91/366d hit=0.472 :: True
    PB-vwap.1.1 [pruned] with_gap pb_vwap->eod n=1325 mean=-4.0bps t=-0.51 t_day=-0.29/291d hit=0.497 :: or15_pb_pm_ext_dist < 0.0065
      PB-vwap.1.1.1 [pruned] with_gap pb_vwap->eod n=2760 mean=-9.1bps t=-1.31 t_day=-0.74/340d hit=0.486 :: or15_ret_with_gap < 0.004
    PB-vwap.1.2 [pruned] with_gap pb_vwap->eod n=1918 mean=4.6bps t=0.87 t_day=0.49/298d hit=0.483 :: pre_atr_pct < 0.027
      PB-vwap.1.2.1 [failed_validation] with_gap pb_vwap->eod n=420 mean=42.5bps t=2.75 t_day=2.55/158d hit=0.557 | val n=63 -59.5bps :: (pre_atr_pct < 0.027) and (pre_open_below_val == 1)
    PB-vwap.1.3 [pruned] against_gap pb_vwap->eod n=9780 mean=-8.0bps t=-1.86 t_day=-0.6/366d hit=0.493 :: True
R0 [pruned] with_gap open->eod n=23036 mean=-16.4bps t=-4.23 t_day=-1.15/373d hit=0.46 :: True
R1 [pruned] with_gap close->d2 n=23036 mean=-36.4bps t=-7.15 t_day=-3.0/373d hit=0.457 :: True
  R1.1 [pruned] against_gap close->d2 n=23036 mean=16.4bps t=3.23 t_day=1.35/373d hit=0.518 :: True
    R1.1.1 [failed_validation] against_gap close->d2 n=1824 mean=27.8bps t=3.77 t_day=2.63/296d hit=0.535 | val n=161 -0.1bps :: pre_avgvol20 < 2356216.8
    R1.1.2 [failed_validation] against_gap close->d2 n=1717 mean=52.4bps t=4.92 t_day=2.32/296d hit=0.549 | val n=204 -18.4bps :: or15_pb_delta_prev_dist >= 0.0618
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R4 [pruned] against_gap open->eod n=23036 mean=-3.6bps t=-0.92 t_day=-0.25/373d hit=0.512 :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=5290 mean=-70.1bps t=-5.28 t_day=-3.59/338d hit=0.423 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=10441 mean=-21.3bps t=-5.06 t_day=-1.92/361d hit=0.451 :: gap_pct >= 0.02 and pre_open_above_vah == 1
  R7.1 [pruned] short or15->eod n=10441 mean=1.3bps t=0.32 t_day=0.12/361d hit=0.508 :: (gap_pct >= 0.02 and pre_open_above_vah == 1) and (True)
S1 [pruned] with_gap close->d2 n=6087 mean=-28.2bps t=-3.27 t_day=-1.95/354d hit=0.448 :: day_gap_held == 1 and day_close_pos > 0.7
S2 [pruned] against_gap close->d1 n=6087 mean=15.0bps t=2.39 t_day=1.13/354d hit=0.532 :: day_gap_held == 1 and day_close_pos > 0.7
```
