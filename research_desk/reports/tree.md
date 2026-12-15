# Hypothesis tree

Nodes: 54 · tested in discovery: 54 · slices scanned by `split`: 3716 · expected false 'promising' by chance at t>=2.0: ~86.7 (validation and holdout exist to catch these)

Status counts: failed_validation 12, pruned 39, too_few 3

```
F1 [pruned] against_gap or15->eod n=5645 mean=-10.9bps t=-1.98 t_day=-1.37/351d hit=0.487 :: or15_ret_with_gap < 0
  F1.1 [pruned] against_gap or15->eod n=2186 mean=-9.6bps t=-0.98 t_day=-0.74/273d hit=0.497 :: (or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)
    F1.1.1 [pruned] against_gap or15->d5 n=2186 mean=40.1bps t=1.33 t_day=1.06/273d hit=0.525 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (True)
    F1.1.2 [pruned] against_gap or15->eod n=651 mean=-1.3bps t=-0.07 t_day=-0.05/174d hit=0.507 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (or15_pb_poc_dist >= 0.0366)
    F1.1.3 [pruned] against_gap or15->eod n=569 mean=0.4bps t=0.01 t_day=0.01/170d hit=0.531 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and ((gap_pct >= 0.05 or gap_pct <= -0.05))
F2 [pruned] long close->d5 n=5662 mean=-78.9bps t=-5.52 t_day=-3.29/342d hit=0.448 :: gap_dir < 0
  F2.1 [pruned] long close->d5 n=2726 mean=-33.5bps t=-1.87 t_day=-0.94/286d hit=0.466 :: (gap_dir < 0) and (pre_above_ema20 == 0)
  F2.2 [pruned] long close->d1 n=5662 mean=13.4bps t=1.75 t_day=0.88/342d hit=0.506 :: (gap_dir < 0) and (True)
    F2.2.1 [failed_validation] long close->d1 n=902 mean=42.6bps t=4.07 t_day=2.63/217d hit=0.563 | val n=99 22.1bps :: ((gap_dir < 0) and (True)) and (day_delta_ratio < -0.0383)
    F2.2.2 [failed_validation] long close->d1 n=891 mean=49.9bps t=4.93 t_day=3.63/205d hit=0.559 | val n=62 7.3bps :: ((gap_dir < 0) and (True)) and (or15_relvol_prev >= 1.6247 and or15_relvol_prev < 3.9017)
F3 [failed_validation] against_gap or15->d1 n=5726 mean=47.5bps t=4.41 t_day=2.32/346d hit=0.559 | val n=698 10.9bps :: gap_dir > 0
  F3.1 [failed_validation] against_gap or15->d1 n=913 mean=40.5bps t=4.37 t_day=3.08/228d hit=0.584 | val n=107 18.5bps :: (gap_dir > 0) and (pre_prev_range_pct < 0.0232)
  F3.2 [failed_validation] against_gap or15->d1 n=810 mean=52.8bps t=3.71 t_day=2.82/232d hit=0.607 | val n=110 6.9bps :: (gap_dir > 0) and (or15_pb_gap50_dist >= 0.0327)
PB-delta_or15 [pruned] with_gap pb_delta_or15->eods n=4442 mean=-10.9bps t=-1.98 t_day=-1.47/345d hit=0.297 :: True
PB-delta_prev [pruned] with_gap pb_delta_prev->eods n=1750 mean=8.4bps t=0.73 t_day=0.57/282d hit=0.403 :: True
PB-ema9_5m [pruned] with_gap pb_ema9_5m->eods n=5968 mean=-7.7bps t=-1.57 t_day=-0.96/353d hit=0.287 :: True
  PB-ema9_5m.1 [pruned] with_gap pb_ema9_5m->eod n=5968 mean=-7.2bps t=-1.14 t_day=-0.53/353d hit=0.482 :: True
PB-gap50 [pruned] with_gap pb_gap50->eods n=3617 mean=-2.6bps t=-0.59 t_day=-0.4/333d hit=0.396 :: True
  PB-gap50.1 [failed_validation] with_gap pb_gap50->eods n=259 mean=43.7bps t=3.82 t_day=2.53/87d hit=0.544 | val n=17 -74.7bps :: or15_pb_ema9_5m_dist >= 0.0083
PB-or15 [pruned] with_gap pb_or15->eods n=6562 mean=-12.7bps t=-3.58 t_day=-2.73/354d hit=0.33 :: True
PB-pm_ext [pruned] with_gap pb_pm_ext->eods n=2373 mean=-2.0bps t=-0.22 t_day=-0.18/309d hit=0.313 :: True
  PB-pm_ext.1 [pruned] with_gap pb_pm_ext->eod n=2373 mean=1.5bps t=0.14 t_day=0.09/309d hit=0.484 :: True
    PB-pm_ext.1.1 [failed_validation] with_gap pb_pm_ext->eod n=197 mean=69.5bps t=3.79 t_day=2.34/111d hit=0.589 | val n=41 -34.5bps :: pre_dist_hi252 >= -0.07
      PB-pm_ext.1.1.1 [pruned] with_gap pb_pm_ext->eod n=495 mean=3.9bps t=0.42 t_day=0.32/186d hit=0.535 :: or15_pb_vwap_dist < 0.0034
      PB-pm_ext.1.1.2 [pruned] with_gap pb_pm_ext->eod n=696 mean=-10.7bps t=-1.09 t_day=-0.31/178d hit=0.513 :: pre_h1_ema_spread < 0.0015
    PB-pm_ext.1.2 [pruned] with_gap pb_pm_ext->eod n=1104 mean=38.7bps t=1.85 t_day=1.66/262d hit=0.509 :: pre_above_ema50 == 1
    PB-pm_ext.1.3 [pruned] with_gap pb_pm_ext->eod n=946 mean=-9.7bps t=-1.04 t_day=-0.68/245d hit=0.506 :: or15_pb_pm_ext_dist < 0.0065
    PB-pm_ext.1.4 [pruned] with_gap pb_pm_ext->eod n=757 mean=47.6bps t=1.58 t_day=1.4/254d hit=0.519 :: pre_pm_vol_ratio >= 0.0277
      PB-pm_ext.1.4.1 [failed_validation] with_gap pb_pm_ext->eod n=109 mean=85.5bps t=3.36 t_day=3.78/81d hit=0.624 | val n=21 -4.0bps :: (pre_pm_vol_ratio >= 0.0277) and (pre_prev_close_pos >= 0.7129)
      PB-pm_ext.1.4.2 [failed_validation] with_gap pb_pm_ext->eod n=205 mean=68.8bps t=3.32 t_day=3.1/140d hit=0.576 | val n=27 -22.7bps :: (pre_pm_vol_ratio >= 0.0277) and (or15_higher_highs_3m >= 2.0)
PB-poc [pruned] with_gap pb_poc->eods n=1780 mean=1.0bps t=0.13 t_day=0.08/275d hit=0.406 :: True
PB-prev_ext [pruned] with_gap pb_prev_ext->eods n=2257 mean=-4.3bps t=-0.87 t_day=-0.56/298d hit=0.392 :: True
PB-va_edge [pruned] with_gap pb_va_edge->eods n=2231 mean=-0.1bps t=-0.02 t_day=-0.01/287d hit=0.404 :: True
PB-vwap [pruned] with_gap pb_vwap->eods n=5249 mean=-5.8bps t=-1.12 t_day=-0.68/347d hit=0.294 :: True
  PB-vwap.1 [pruned] with_gap pb_vwap->eod n=5249 mean=-1.5bps t=-0.22 t_day=-0.1/347d hit=0.483 :: True
    PB-vwap.1.1 [pruned] with_gap pb_vwap->eod n=759 mean=1.7bps t=0.17 t_day=0.1/222d hit=0.53 :: or15_pb_pm_ext_dist < 0.0065
      PB-vwap.1.1.1 [pruned] with_gap pb_vwap->eod n=1510 mean=4.2bps t=0.44 t_day=0.34/278d hit=0.509 :: or15_ret_with_gap < 0.004
    PB-vwap.1.2 [pruned] with_gap pb_vwap->eod n=1236 mean=10.0bps t=1.43 t_day=1.15/261d hit=0.502 :: pre_atr_pct < 0.027
      PB-vwap.1.2.1 [failed_validation] with_gap pb_vwap->eod n=420 mean=42.5bps t=2.75 t_day=2.55/158d hit=0.557 | val n=63 -59.5bps :: (pre_atr_pct < 0.027) and (pre_open_below_val == 1)
    PB-vwap.1.3 [pruned] against_gap pb_vwap->eod n=5249 mean=-18.5bps t=-2.74 t_day=-1.26/347d hit=0.481 :: True
R0 [pruned] with_gap open->eod n=11506 mean=-8.9bps t=-1.64 t_day=-0.86/366d hit=0.47 :: True
R1 [pruned] with_gap close->d2 n=11506 mean=-44.2bps t=-6.25 t_day=-3.13/366d hit=0.459 :: True
  R1.1 [pruned] against_gap close->d2 n=11506 mean=24.2bps t=3.42 t_day=1.71/366d hit=0.516 :: True
    R1.1.1 [failed_validation] against_gap close->d2 n=1824 mean=27.8bps t=3.77 t_day=2.63/296d hit=0.535 | val n=161 -0.1bps :: pre_avgvol20 < 2356216.8
    R1.1.2 [failed_validation] against_gap close->d2 n=1717 mean=52.4bps t=4.92 t_day=2.32/296d hit=0.549 | val n=204 -18.4bps :: or15_pb_delta_prev_dist >= 0.0618
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R4 [pruned] against_gap open->eod n=11506 mean=-11.1bps t=-2.05 t_day=-1.08/366d hit=0.499 :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=2494 mean=-93.9bps t=-5.12 t_day=-3.87/297d hit=0.431 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=5381 mean=-27.1bps t=-4.22 t_day=-1.92/344d hit=0.434 :: gap_pct >= 0.02 and pre_open_above_vah == 1
  R7.1 [pruned] short or15->eod n=5381 mean=7.1bps t=1.1 t_day=0.5/344d hit=0.524 :: (gap_pct >= 0.02 and pre_open_above_vah == 1) and (True)
S1 [pruned] with_gap close->d2 n=2855 mean=-32.5bps t=-3.06 t_day=-2.0/326d hit=0.46 :: day_gap_held == 1 and day_close_pos > 0.7
S2 [pruned] against_gap close->d1 n=2855 mean=11.3bps t=1.26 t_day=0.83/326d hit=0.524 :: day_gap_held == 1 and day_close_pos > 0.7
```
