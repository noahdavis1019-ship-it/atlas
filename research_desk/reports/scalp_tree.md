# Hypothesis tree

Nodes: 31 · tested in discovery: 31 · slices scanned by `split`: 14 · expected false 'promising' by chance at t>=2.0: ~1.0 (validation and holdout exist to catch these)

Status counts: pruned 31

```
S-t0945-eod [pruned] with_gap t0945->eod n=13053 mean=2.8bps t=1.87 t_day=1.05/374d hit=0.496 :: True
  S-t0945-eod.1 [pruned] with_gap t0945->eod n=885 mean=13.7bps t=1.74 t_day=1.41/283d hit=0.528 :: sc_relvol >= 2.0
  S-t0945-eod.2 [pruned] long t0945->eod n=864 mean=11.7bps t=1.49 t_day=0.48/248d hit=0.52 :: sc_gap <= -0.005 and sc_prev_gap <= -0.005
S-t0945-m15 [pruned] with_gap t0945->m15 n=13051 mean=-3.1bps t=-6.34 t_day=-4.09/374d hit=0.459 :: True
S-t0945-m30 [pruned] with_gap t0945->m30 n=13042 mean=-3.3bps t=-4.47 t_day=-2.4/374d hit=0.477 :: True
S-t0945-m60 [pruned] with_gap t0945->m60 n=13041 mean=-2.3bps t=-2.77 t_day=-1.81/374d hit=0.482 :: True
S-t1000-eod [pruned] with_gap t1000->eod n=13053 mean=2.4bps t=1.78 t_day=0.95/374d hit=0.493 :: True
  S-t1000-eod.1 [pruned] with_gap t1000->eod n=828 mean=18.2bps t=2.5 t_day=2.02/290d hit=0.543 :: sc_relvol >= 2.0
    S-t1000-eod.1.1 [pruned] with_gap t1000->eod n=322 mean=31.6bps t=2.65 t_day=1.69/179d hit=0.571 :: (sc_relvol >= 2.0) and (gap_dir * sc_or15_break_atr > 0)
  S-t1000-eod.2 [pruned] with_gap t1000->eod n=4802 mean=4.2bps t=1.94 t_day=1.11/374d hit=0.498 :: gap_dir * sc_or15_break_atr > 0
S-t1000-m15 [pruned] with_gap t1000->m15 n=13042 mean=-1.1bps t=-2.31 t_day=-0.98/374d hit=0.467 :: True
S-t1000-m30 [pruned] with_gap t1000->m30 n=13043 mean=-1.7bps t=-3.03 t_day=-1.81/374d hit=0.482 :: True
S-t1000-m60 [pruned] with_gap t1000->m60 n=13040 mean=-1.7bps t=-2.25 t_day=-1.37/374d hit=0.478 :: True
S-t1030-eod [pruned] with_gap t1030->eod n=13045 mean=1.3bps t=1.06 t_day=0.56/374d hit=0.491 :: True
S-t1030-m15 [pruned] with_gap t1030->m15 n=13033 mean=-2.0bps t=-5.92 t_day=-3.62/374d hit=0.458 :: True
S-t1030-m30 [pruned] with_gap t1030->m30 n=13032 mean=-2.2bps t=-4.66 t_day=-2.54/374d hit=0.47 :: True
S-t1030-m60 [pruned] with_gap t1030->m60 n=13018 mean=-2.7bps t=-4.41 t_day=-2.66/374d hit=0.474 :: True
S-t1100-eod [pruned] with_gap t1100->eod n=13033 mean=-1.6bps t=-1.38 t_day=-0.85/374d hit=0.481 :: True
S-t1100-m15 [pruned] with_gap t1100->m15 n=13013 mean=-2.6bps t=-7.81 t_day=-3.26/374d hit=0.456 :: True
S-t1100-m30 [pruned] with_gap t1100->m30 n=13006 mean=-3.2bps t=-7.52 t_day=-3.5/374d hit=0.455 :: True
S-t1100-m60 [pruned] with_gap t1100->m60 n=12998 mean=-2.7bps t=-4.99 t_day=-2.74/374d hit=0.471 :: True
S-t1400-eod [pruned] with_gap t1400->eod n=12883 mean=-2.6bps t=-4.05 t_day=-1.9/374d hit=0.462 :: True
S-t1400-m15 [pruned] with_gap t1400->m15 n=12830 mean=-2.5bps t=-10.35 t_day=-4.76/374d hit=0.429 :: True
S-t1400-m30 [pruned] with_gap t1400->m30 n=12839 mean=-2.4bps t=-6.99 t_day=-3.08/374d hit=0.446 :: True
S-t1400-m60 [pruned] with_gap t1400->m60 n=12849 mean=-2.3bps t=-5.2 t_day=-2.43/374d hit=0.462 :: True
S-t1500-eod [pruned] with_gap t1500->eod n=12897 mean=-3.3bps t=-6.66 t_day=-2.68/374d hit=0.46 :: True
S-t1500-m15 [pruned] with_gap t1500->m15 n=12853 mean=-2.4bps t=-10.85 t_day=-3.7/374d hit=0.413 :: True
S-t1500-m30 [pruned] with_gap t1500->m30 n=12882 mean=-2.5bps t=-8.0 t_day=-2.97/374d hit=0.433 :: True
S-t1530-eod [pruned] with_gap t1530->eod n=12934 mean=-3.9bps t=-10.13 t_day=-4.3/374d hit=0.439 :: True
  S-t1530-eod.1 [pruned] with_gap t1530->eod n=1486 mean=-5.2bps t=-7.49 t_day=-4.35/373d hit=0.413 :: symbol in ['SPY','QQQ','IWM','DIA']
S-t1530-m15 [pruned] with_gap t1530->m15 n=12925 mean=-2.8bps t=-11.48 t_day=-4.17/374d hit=0.41 :: True
```
