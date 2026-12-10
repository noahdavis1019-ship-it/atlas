# Hypothesis tree

Nodes: 33 · tested in discovery: 33 · slices scanned by `split`: 1183 · expected false 'promising' by chance at t>=2.0: ~28.0 (validation and holdout exist to catch these)

Status counts: promising 8, pruned 22, too_few 3

```
F1 [pruned] against_gap or15->eod n=1610 mean=-4.2bps t=-0.61 hit=0.499 :: or15_ret_with_gap < 0
F2 [promising] long close->d5 n=1364 mean=150.3bps t=7.83 hit=0.573 :: gap_dir < 0
  F2.1 [promising] long close->d5 n=632 mean=228.4bps t=7.47 hit=0.627 :: (gap_dir < 0) and (pre_above_ema20 == 0)
PB-delta_or15 [pruned] with_gap pb_delta_or15->eods n=1120 mean=-17.3bps t=-3.51 hit=0.241 :: True
PB-delta_prev [pruned] with_gap pb_delta_prev->eods n=350 mean=-21.3bps t=-2.38 hit=0.286 :: True
PB-ema9_5m [pruned] with_gap pb_ema9_5m->eods n=1516 mean=-8.6bps t=-1.91 hit=0.247 :: True
  PB-ema9_5m.1 [pruned] with_gap pb_ema9_5m->eod n=1516 mean=5.7bps t=0.78 hit=0.491 :: True
PB-gap50 [pruned] with_gap pb_gap50->eods n=900 mean=-10.3bps t=-1.86 hit=0.329 :: True
PB-or15 [pruned] with_gap pb_or15->eods n=1661 mean=-11.5bps t=-2.73 hit=0.285 :: True
PB-pm_ext [pruned] with_gap pb_pm_ext->eods n=571 mean=2.3bps t=0.26 hit=0.282 :: True
  PB-pm_ext.1 [promising] with_gap pb_pm_ext->eod n=571 mean=29.2bps t=2.55 hit=0.524 :: True
    PB-pm_ext.1.1 [promising] with_gap pb_pm_ext->eod n=177 mean=80.7bps t=4.12 hit=0.588 :: pre_dist_hi252 >= -0.07
      PB-pm_ext.1.1.1 [pruned] with_gap pb_pm_ext->eod n=135 mean=51.0bps t=2.67 hit=0.578 :: or15_pb_vwap_dist < 0.0034
      PB-pm_ext.1.1.2 [pruned] with_gap pb_pm_ext->eod n=299 mean=11.6bps t=0.74 hit=0.512 :: pre_h1_ema_spread < 0.0015
    PB-pm_ext.1.2 [promising] with_gap pb_pm_ext->eod n=336 mean=55.5bps t=3.48 hit=0.574 :: pre_above_ema50 == 1
    PB-pm_ext.1.3 [promising] with_gap pb_pm_ext->eod n=269 mean=59.3bps t=3.71 hit=0.595 :: or15_pb_pm_ext_dist < 0.0065
PB-poc [pruned] with_gap pb_poc->eods n=319 mean=-28.7bps t=-2.85 hit=0.273 :: True
PB-prev_ext [pruned] with_gap pb_prev_ext->eods n=528 mean=-20.7bps t=-3.44 hit=0.348 :: True
PB-va_edge [pruned] with_gap pb_va_edge->eods n=444 mean=-18.0bps t=-2.48 hit=0.342 :: True
PB-vwap [pruned] with_gap pb_vwap->eods n=1304 mean=-12.7bps t=-2.59 hit=0.236 :: True
  PB-vwap.1 [pruned] with_gap pb_vwap->eod n=1304 mean=0.8bps t=0.09 hit=0.486 :: True
    PB-vwap.1.1 [promising] with_gap pb_vwap->eod n=225 mean=69.1bps t=4.1 hit=0.582 :: or15_pb_pm_ext_dist < 0.0065
      PB-vwap.1.1.1 [pruned] with_gap pb_vwap->eod n=426 mean=-13.5bps t=-1.07 hit=0.502 :: or15_ret_with_gap < 0.004
R0 [pruned] with_gap open->eod n=3000 mean=-19.0bps t=-2.8 hit=0.46 :: True
R1 [pruned] with_gap close->d2 n=3000 mean=-29.9bps t=-3.5 hit=0.458 :: True
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- hit=- :: news_cat == 'earnings'
R4 [pruned] against_gap open->eod n=3000 mean=-1.0bps t=-0.15 hit=0.516 :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=858 mean=9.0bps t=0.52 hit=0.492 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=1565 mean=-6.6bps t=-0.93 hit=0.498 :: gap_pct >= 0.02 and pre_open_above_vah == 1
S1 [pruned] with_gap close->d2 n=923 mean=-27.8bps t=-1.85 hit=0.462 :: day_gap_held == 1 and day_close_pos > 0.7
S2 [promising] against_gap close->d1 n=923 mean=45.3bps t=4.25 hit=0.561 :: day_gap_held == 1 and day_close_pos > 0.7
```
