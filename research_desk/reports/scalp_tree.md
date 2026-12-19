# Hypothesis tree

Nodes: 32 · tested in discovery: 32 · slices scanned by `split`: 159 · expected false 'promising' by chance at t>=2.0: ~4.4 (validation and holdout exist to catch these)

Status counts: pruned 32

```
S-t0945-eod [pruned] with_gap t0945->eod n=17541 mean=1.7bps t=1.44 t_day=0.64/374d hit=0.494 :: True
  S-t0945-eod.1 [pruned] with_gap t0945->eod n=1112 mean=8.2bps t=1.19 t_day=0.7/295d hit=0.51 :: sc_relvol >= 2.0
  S-t0945-eod.2 [pruned] long t0945->eod n=1028 mean=10.1bps t=1.45 t_day=0.39/250d hit=0.518 :: sc_gap <= -0.005 and sc_prev_gap <= -0.005
S-t0945-m15 [pruned] with_gap t0945->m15 n=17539 mean=-3.1bps t=-8.17 t_day=-4.25/374d hit=0.457 :: True
S-t0945-m30 [pruned] with_gap t0945->m30 n=17530 mean=-3.6bps t=-6.22 t_day=-2.53/374d hit=0.474 :: True
S-t0945-m60 [pruned] with_gap t0945->m60 n=17528 mean=-2.6bps t=-3.95 t_day=-2.15/374d hit=0.478 :: True
S-t1000-eod [pruned] with_gap t1000->eod n=17541 mean=1.7bps t=1.6 t_day=0.69/374d hit=0.491 :: True
  S-t1000-eod.1 [pruned] with_gap t1000->eod n=1028 mean=17.0bps t=2.69 t_day=2.01/296d hit=0.533 :: sc_relvol >= 2.0
    S-t1000-eod.1.1 [pruned] with_gap t1000->eod n=403 mean=25.7bps t=2.56 t_day=1.46/189d hit=0.563 :: (sc_relvol >= 2.0) and (gap_dir * sc_or15_break_atr > 0)
  S-t1000-eod.2 [pruned] with_gap t1000->eod n=6492 mean=2.3bps t=1.37 t_day=0.67/374d hit=0.492 :: gap_dir * sc_or15_break_atr > 0
  S-t1000-eod.3 [pruned] with_gap t1000->eod n=84 mean=25.6bps t=3.18 t_day=2.44/57d hit=0.607 :: symbol in ['SPY','QQQ'] and sc_or15_break_atr == sc_or15_break_atr and sc_or15_break_atr != 0 and sc_gap * sc_or15_break_atr < 0 and (sc_gap >= 0.0033 or sc_gap <= -0.0033)
S-t1000-m15 [pruned] with_gap t1000->m15 n=17530 mean=-1.4bps t=-3.82 t_day=-1.42/374d hit=0.462 :: True
S-t1000-m30 [pruned] with_gap t1000->m30 n=17531 mean=-2.2bps t=-4.89 t_day=-2.56/374d hit=0.475 :: True
S-t1000-m60 [pruned] with_gap t1000->m60 n=17528 mean=-2.0bps t=-3.51 t_day=-1.84/374d hit=0.475 :: True
S-t1030-eod [pruned] with_gap t1030->eod n=17533 mean=0.9bps t=0.91 t_day=0.38/374d hit=0.49 :: True
S-t1030-m15 [pruned] with_gap t1030->m15 n=17520 mean=-2.0bps t=-7.49 t_day=-3.89/374d hit=0.456 :: True
S-t1030-m30 [pruned] with_gap t1030->m30 n=17520 mean=-2.0bps t=-5.58 t_day=-2.57/374d hit=0.47 :: True
S-t1030-m60 [pruned] with_gap t1030->m60 n=17505 mean=-2.7bps t=-5.68 t_day=-2.93/374d hit=0.47 :: True
S-t1100-eod [pruned] with_gap t1100->eod n=17521 mean=-2.4bps t=-2.5 t_day=-1.24/374d hit=0.481 :: True
S-t1100-m15 [pruned] with_gap t1100->m15 n=17501 mean=-2.8bps t=-10.85 t_day=-3.76/374d hit=0.446 :: True
S-t1100-m30 [pruned] with_gap t1100->m30 n=17493 mean=-3.5bps t=-10.5 t_day=-4.04/374d hit=0.448 :: True
S-t1100-m60 [pruned] with_gap t1100->m60 n=17484 mean=-3.2bps t=-7.5 t_day=-3.45/374d hit=0.462 :: True
S-t1400-eod [pruned] with_gap t1400->eod n=17327 mean=-2.6bps t=-5.08 t_day=-1.98/374d hit=0.463 :: True
S-t1400-m15 [pruned] with_gap t1400->m15 n=17270 mean=-2.6bps t=-13.55 t_day=-5.16/374d hit=0.42 :: True
S-t1400-m30 [pruned] with_gap t1400->m30 n=17281 mean=-2.6bps t=-9.52 t_day=-3.49/374d hit=0.44 :: True
S-t1400-m60 [pruned] with_gap t1400->m60 n=17291 mean=-2.7bps t=-7.61 t_day=-2.97/374d hit=0.455 :: True
S-t1500-eod [pruned] with_gap t1500->eod n=17347 mean=-2.9bps t=-7.56 t_day=-2.51/374d hit=0.461 :: True
S-t1500-m15 [pruned] with_gap t1500->m15 n=17301 mean=-2.3bps t=-13.34 t_day=-3.77/374d hit=0.405 :: True
S-t1500-m30 [pruned] with_gap t1500->m30 n=17332 mean=-2.4bps t=-9.65 t_day=-2.96/374d hit=0.43 :: True
S-t1530-eod [pruned] with_gap t1530->eod n=17386 mean=-3.7bps t=-12.21 t_day=-4.32/374d hit=0.441 :: True
  S-t1530-eod.1 [pruned] with_gap t1530->eod n=1486 mean=-5.2bps t=-7.49 t_day=-4.35/373d hit=0.413 :: symbol in ['SPY','QQQ','IWM','DIA']
S-t1530-m15 [pruned] with_gap t1530->m15 n=17377 mean=-2.8bps t=-14.44 t_day=-4.32/374d hit=0.406 :: True
```
