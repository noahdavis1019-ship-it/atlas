# Hypothesis tree

Nodes: 54 · tested in discovery: 54 · slices scanned by `split`: 3716 · expected false 'promising' by chance at t>=2.0: ~86.7 (validation and holdout exist to catch these)

Status counts: failed_validation 12, pruned 39, too_few 3

```
F1 [pruned] against_gap or15->eod n=8368 mean=-3.5bps t=-0.81 t_day=-0.22/360d hit=0.5 :: or15_ret_with_gap < 0
  F1.1 [pruned] against_gap or15->eod n=3305 mean=7.7bps t=1.07 t_day=0.32/311d hit=0.523 :: (or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)
    F1.1.1 [pruned] against_gap or15->d5 n=3305 mean=30.1bps t=1.34 t_day=0.98/311d hit=0.516 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (True)
    F1.1.2 [pruned] against_gap or15->eod n=1108 mean=52.8bps t=4.16 t_day=1.12/218d hit=0.581 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and (or15_pb_poc_dist >= 0.0366)
    F1.1.3 [pruned] against_gap or15->eod n=987 mean=53.1bps t=3.07 t_day=0.93/206d hit=0.604 :: ((or15_ret_with_gap < 0) and (or15_relvol_prev < 1.6435)) and ((gap_pct >= 0.05 or gap_pct <= -0.05))
F2 [pruned] long close->d5 n=8486 mean=-90.3bps t=-8.23 t_day=-4.42/355d hit=0.429 :: gap_dir < 0
  F2.1 [pruned] long close->d5 n=4325 mean=-61.0bps t=-4.75 t_day=-2.19/310d hit=0.445 :: (gap_dir < 0) and (pre_above_ema20 == 0)
  F2.2 [pruned] long close->d1 n=8486 mean=14.8bps t=2.62 t_day=1.27/355d hit=0.501 :: (gap_dir < 0) and (True)
    F2.2.1 [failed_validation] long close->d1 n=902 mean=42.6bps t=4.07 t_day=2.63/217d hit=0.563 | val n=99 22.1bps :: ((gap_dir < 0) and (True)) and (day_delta_ratio < -0.0383)
    F2.2.2 [failed_validation] long close->d1 n=891 mean=49.9bps t=4.93 t_day=3.63/205d hit=0.559 | val n=62 7.3bps :: ((gap_dir < 0) and (True)) and (or15_relvol_prev >= 1.6247 and or15_relvol_prev < 3.9017)
F3 [failed_validation] against_gap or15->d1 n=5726 mean=47.5bps t=4.41 t_day=2.32/346d hit=0.559 | val n=698 10.9bps :: gap_dir > 0
  F3.1 [failed_validation] against_gap or15->d1 n=913 mean=40.5bps t=4.37 t_day=3.08/228d hit=0.584 | val n=107 18.5bps :: (gap_dir > 0) and (pre_prev_range_pct < 0.0232)
  F3.2 [failed_validation] against_gap or15->d1 n=810 mean=52.8bps t=3.71 t_day=2.82/232d hit=0.607 | val n=110 6.9bps :: (gap_dir > 0) and (or15_pb_gap50_dist >= 0.0327)
PB-delta_or15 [pruned] with_gap pb_delta_or15->eods n=6423 mean=-16.4bps t=-5.36 t_day=-2.86/361d hit=0.282 :: True
PB-delta_prev [pruned] with_gap pb_delta_prev->eods n=2498 mean=-0.6bps t=-0.12 t_day=-0.06/314d hit=0.387 :: True
PB-ema9_5m [pruned] with_gap pb_ema9_5m->eods n=8211 mean=-8.7bps t=-2.58 t_day=-1.52/362d hit=0.279 :: True
  PB-ema9_5m.1 [pruned] with_gap pb_ema9_5m->eod n=8211 mean=-12.3bps t=-2.59 t_day=-0.93/362d hit=0.471 :: True
PB-gap50 [pruned] with_gap pb_gap50->eods n=5484 mean=-3.4bps t=-1.05 t_day=-0.56/348d hit=0.376 :: True
  PB-gap50.1 [failed_validation] with_gap pb_gap50->eods n=259 mean=43.7bps t=3.82 t_day=2.53/87d hit=0.544 | val n=17 -74.7bps :: or15_pb_ema9_5m_dist >= 0.0083
PB-or15 [pruned] with_gap pb_or15->eods n=9887 mean=-10.7bps t=-4.12 t_day=-2.27/363d hit=0.328 :: True
PB-pm_ext [pruned] with_gap pb_pm_ext->eods n=3345 mean=-5.6bps t=-1.06 t_day=-0.75/332d hit=0.308 :: True
  PB-pm_ext.1 [pruned] with_gap pb_pm_ext->eod n=3345 mean=-4.7bps t=-0.7 t_day=-0.32/332d hit=0.472 :: True
    PB-pm_ext.1.1 [failed_validation] with_gap pb_pm_ext->eod n=197 mean=69.5bps t=3.79 t_day=2.34/111d hit=0.589 | val n=41 -34.5bps :: pre_dist_hi252 >= -0.07
      PB-pm_ext.1.1.1 [pruned] with_gap pb_pm_ext->eod n=708 mean=-2.0bps t=-0.24 t_day=-0.13/214d hit=0.504 :: or15_pb_vwap_dist < 0.0034
      PB-pm_ext.1.1.2 [pruned] with_gap pb_pm_ext->eod n=700 mean=-8.0bps t=-0.8 t_day=-0.24/178d hit=0.513 :: pre_h1_ema_spread < 0.0015
    PB-pm_ext.1.2 [pruned] with_gap pb_pm_ext->eod n=1573 mean=21.6bps t=1.77 t_day=1.2/295d hit=0.497 :: pre_above_ema50 == 1
    PB-pm_ext.1.3 [pruned] with_gap pb_pm_ext->eod n=1353 mean=-15.7bps t=-2.19 t_day=-1.09/272d hit=0.477 :: or15_pb_pm_ext_dist < 0.0065
    PB-pm_ext.1.4 [pruned] with_gap pb_pm_ext->eod n=1014 mean=41.6bps t=2.37 t_day=1.93/284d hit=0.535 :: pre_pm_vol_ratio >= 0.0277
      PB-pm_ext.1.4.1 [failed_validation] with_gap pb_pm_ext->eod n=109 mean=85.5bps t=3.36 t_day=3.78/81d hit=0.624 | val n=21 -4.0bps :: (pre_pm_vol_ratio >= 0.0277) and (pre_prev_close_pos >= 0.7129)
      PB-pm_ext.1.4.2 [failed_validation] with_gap pb_pm_ext->eod n=205 mean=68.8bps t=3.32 t_day=3.1/140d hit=0.576 | val n=27 -22.7bps :: (pre_pm_vol_ratio >= 0.0277) and (or15_higher_highs_3m >= 2.0)
PB-poc [pruned] with_gap pb_poc->eods n=2553 mean=7.3bps t=1.07 t_day=0.67/314d hit=0.398 :: True
PB-prev_ext [pruned] with_gap pb_prev_ext->eods n=3477 mean=-4.7bps t=-1.21 t_day=-0.68/325d hit=0.375 :: True
PB-va_edge [pruned] with_gap pb_va_edge->eods n=3254 mean=-1.1bps t=-0.26 t_day=-0.14/321d hit=0.393 :: True
PB-vwap [pruned] with_gap pb_vwap->eods n=7321 mean=-14.4bps t=-4.83 t_day=-2.4/360d hit=0.279 :: True
  PB-vwap.1 [pruned] with_gap pb_vwap->eod n=7321 mean=-14.7bps t=-3.2 t_day=-0.97/360d hit=0.468 :: True
    PB-vwap.1.1 [pruned] with_gap pb_vwap->eod n=1044 mean=-7.6bps t=-0.94 t_day=-0.49/252d hit=0.498 :: or15_pb_pm_ext_dist < 0.0065
      PB-vwap.1.1.1 [pruned] with_gap pb_vwap->eod n=2106 mean=-4.6bps t=-0.65 t_day=-0.32/307d hit=0.492 :: or15_ret_with_gap < 0.004
    PB-vwap.1.2 [pruned] with_gap pb_vwap->eod n=1669 mean=5.6bps t=0.96 t_day=0.54/278d hit=0.49 :: pre_atr_pct < 0.027
      PB-vwap.1.2.1 [failed_validation] with_gap pb_vwap->eod n=420 mean=42.5bps t=2.75 t_day=2.55/158d hit=0.557 | val n=63 -59.5bps :: (pre_atr_pct < 0.027) and (pre_open_below_val == 1)
    PB-vwap.1.3 [pruned] against_gap pb_vwap->eod n=7321 mean=-5.3bps t=-1.16 t_day=-0.35/360d hit=0.497 :: True
R0 [pruned] with_gap open->eod n=17048 mean=-17.2bps t=-4.27 t_day=-1.09/370d hit=0.456 :: True
R1 [pruned] with_gap close->d2 n=17048 mean=-33.4bps t=-6.2 t_day=-2.74/370d hit=0.461 :: True
  R1.1 [pruned] against_gap close->d2 n=17048 mean=13.4bps t=2.49 t_day=1.1/370d hit=0.513 :: True
    R1.1.1 [failed_validation] against_gap close->d2 n=1824 mean=27.8bps t=3.77 t_day=2.63/296d hit=0.535 | val n=161 -0.1bps :: pre_avgvol20 < 2356216.8
    R1.1.2 [failed_validation] against_gap close->d2 n=1717 mean=52.4bps t=4.92 t_day=2.32/296d hit=0.549 | val n=204 -18.4bps :: or15_pb_delta_prev_dist >= 0.0618
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'earnings'
R4 [pruned] against_gap open->eod n=17048 mean=-2.8bps t=-0.69 t_day=-0.18/370d hit=0.513 :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- t_day=-/-d hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=3743 mean=-66.8bps t=-4.72 t_day=-3.53/322d hit=0.431 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=7794 mean=-15.5bps t=-3.42 t_day=-1.22/353d hit=0.459 :: gap_pct >= 0.02 and pre_open_above_vah == 1
  R7.1 [pruned] short or15->eod n=7794 mean=-4.5bps t=-0.99 t_day=-0.36/353d hit=0.499 :: (gap_pct >= 0.02 and pre_open_above_vah == 1) and (True)
S1 [pruned] with_gap close->d2 n=4806 mean=-32.5bps t=-3.92 t_day=-2.08/344d hit=0.451 :: day_gap_held == 1 and day_close_pos > 0.7
S2 [pruned] against_gap close->d1 n=4806 mean=23.2bps t=3.59 t_day=1.53/344d hit=0.54 :: day_gap_held == 1 and day_close_pos > 0.7
```
