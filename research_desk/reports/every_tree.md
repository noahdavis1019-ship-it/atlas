# Hypothesis tree

Nodes: 20 · tested in discovery: 20 · slices scanned by `split`: 9 · expected false 'promising' by chance at t>=2.0: ~0.7 (validation and holdout exist to catch these)

Status counts: failed_validation 1, pruned 19

```
E-dclose-d1 [pruned] long dclose->d1 n=185942 mean=-10.4bps t=-24.65 t_day=-5.06/374d hit=0.467 :: True
E-dclose-d10 [pruned] long dclose->d10 n=185942 mean=-12.3bps t=-9.4 t_day=-0.67/18d hit=0.479 :: True
  E-dclose-d10.CB [pruned] long dclose->d10 n=4707 mean=6.9bps t=0.83 t_day=0.21/13d hit=0.481 :: (pre_tight == 1) and (pre_atr_q120 <= 0.2) and (d0_hi20 == 1)
  E-dclose-d10.HI20 [pruned] long dclose->d10 n=25753 mean=-21.1bps t=-6.18 t_day=-1.0/18d hit=0.474 :: (pre_tight == 1) and (d0_hi20 == 1)
  E-dclose-d10.PEAD [pruned] long dclose->d10 n=713 mean=-17.8bps t=-0.9 t_day=-0.75/18d hit=0.477 :: (pre_tight == 1) and (earn_8k == 1) and (d0_ret >= 0.04)
  E-dclose-d10.PEADm [pruned] long dclose->d10 n=656 mean=7.7bps t=0.3 t_day=0.24/18d hit=0.482 :: (pre_tight == 1) and (earn_8k == 1) and (d0_ret <= -0.04)
  E-dclose-d10.RES [pruned] long dclose->d10 n=2016 mean=-43.6bps t=-3.74 t_day=-1.0/12d hit=0.453 :: (pre_tight == 1) and (d0_spy_ret <= -0.015) and (d0_ret > 0)
E-dclose-d2 [pruned] long dclose->d2 n=185942 mean=-10.7bps t=-18.02 t_day=-3.67/374d hit=0.475 :: True
E-dclose-d5 [pruned] long dclose->d5 n=185942 mean=-11.6bps t=-12.4 t_day=-1.33/79d hit=0.479 :: True
  E-dclose-d5.FB [pruned] short dclose->d5 n=647 mean=-6.6bps t=-0.29 t_day=-0.28/69d hit=0.487 :: (pre_tight == 1) and (pre_hi20 == 1) and (d0_ret <= -0.02) and (d0_relvol >= 1.5)
  E-dclose-d5.PEAD [pruned] long dclose->d5 n=713 mean=-26.9bps t=-1.84 t_day=-1.71/73d hit=0.44 :: (pre_tight == 1) and (earn_8k == 1) and (d0_ret >= 0.04)
  E-dclose-d5.PEADm [pruned] long dclose->d5 n=656 mean=-15.5bps t=-0.9 t_day=-0.76/72d hit=0.471 :: (pre_tight == 1) and (earn_8k == 1) and (d0_ret <= -0.04)
  E-dclose-d5.PRE [pruned] long dclose->d5 n=1140 mean=15.6bps t=1.19 t_day=0.82/41d hit=0.528 :: (pre_tight == 1) and (pre_earn_k == 6)
  E-dclose-d5.PREK [failed_validation] long dclose->d5 n=2893 mean=32.4bps t=5.2 t_day=2.37/77d hit=0.541 | val n=980 -84.3bps :: (pre_tight == 1) and (pre_earn_conf_k == 6)
  E-dclose-d5.PREKP [pruned] long dclose->d5 n=2649 mean=29.0bps t=3.84 t_day=1.9/76d hit=0.537 :: (pre_tight == 1) and (pre_earn_pred_k == 6)
E-dopen-d1 [pruned] long dopen->d1 n=185942 mean=-11.0bps t=-20.43 t_day=-4.09/374d hit=0.474 :: True
E-dopen-d10 [pruned] long dopen->d10 n=185942 mean=-13.0bps t=-9.59 t_day=-0.67/18d hit=0.479 :: True
  E-dopen-d10.H52C [pruned] long dopen->d10 n=24855 mean=-9.0bps t=-3.0 t_day=-0.45/18d hit=0.487 :: (pre_tight == 1) and (pre_dist_hi252 >= -0.02)
E-dopen-d2 [pruned] long dopen->d2 n=185942 mean=-11.4bps t=-16.62 t_day=-3.31/374d hit=0.477 :: True
E-dopen-d5 [pruned] long dopen->d5 n=185942 mean=-12.2bps t=-12.29 t_day=-1.25/79d hit=0.48 :: True
```
