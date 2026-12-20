# Hypothesis tree

Nodes: 20 · tested in discovery: 20 · slices scanned by `split`: 9 · expected false 'promising' by chance at t>=2.0: ~0.7 (validation and holdout exist to catch these)

Status counts: promising 1, pruned 19

```
E-dclose-d1 [pruned] long dclose->d1 n=185942 mean=-10.4bps t=-24.65 t_day=-5.06/374d hit=0.467 :: True
E-dclose-d10 [pruned] long dclose->d10 n=185942 mean=-12.3bps t=-9.4 t_day=-0.67/18d hit=0.479 :: True
  E-dclose-d10.CB [pruned] long dclose->d10 n=4697 mean=6.8bps t=0.81 t_day=0.2/13d hit=0.481 :: (pre_tight == 1) and (pre_atr_q120 <= 0.2) and (d0_hi20 == 1)
  E-dclose-d10.HI20 [pruned] long dclose->d10 n=25694 mean=-21.0bps t=-6.15 t_day=-1.0/18d hit=0.474 :: (pre_tight == 1) and (d0_hi20 == 1)
  E-dclose-d10.PEAD [pruned] long dclose->d10 n=715 mean=-18.3bps t=-0.93 t_day=-0.77/18d hit=0.476 :: (pre_tight == 1) and (earn_8k == 1) and (d0_ret >= 0.04)
  E-dclose-d10.PEADm [pruned] long dclose->d10 n=657 mean=7.3bps t=0.29 t_day=0.23/18d hit=0.481 :: (pre_tight == 1) and (earn_8k == 1) and (d0_ret <= -0.04)
  E-dclose-d10.RES [pruned] long dclose->d10 n=2016 mean=-43.6bps t=-3.74 t_day=-1.0/12d hit=0.453 :: (pre_tight == 1) and (d0_spy_ret <= -0.015) and (d0_ret > 0)
E-dclose-d2 [pruned] long dclose->d2 n=185942 mean=-10.7bps t=-18.02 t_day=-3.67/374d hit=0.475 :: True
E-dclose-d5 [pruned] long dclose->d5 n=185942 mean=-11.6bps t=-12.4 t_day=-1.33/79d hit=0.479 :: True
  E-dclose-d5.FB [pruned] short dclose->d5 n=646 mean=-7.7bps t=-0.35 t_day=-0.33/69d hit=0.486 :: (pre_tight == 1) and (pre_hi20 == 1) and (d0_ret <= -0.02) and (d0_relvol >= 1.5)
  E-dclose-d5.PEAD [pruned] long dclose->d5 n=715 mean=-27.0bps t=-1.85 t_day=-1.72/73d hit=0.441 :: (pre_tight == 1) and (earn_8k == 1) and (d0_ret >= 0.04)
  E-dclose-d5.PEADm [pruned] long dclose->d5 n=657 mean=-15.7bps t=-0.91 t_day=-0.77/72d hit=0.47 :: (pre_tight == 1) and (earn_8k == 1) and (d0_ret <= -0.04)
  E-dclose-d5.PRE [pruned] long dclose->d5 n=1142 mean=15.5bps t=1.18 t_day=0.81/40d hit=0.528 :: (pre_tight == 1) and (pre_earn_k == 6)
  E-dclose-d5.PREK [promising] long dclose->d5 n=2894 mean=32.7bps t=5.27 t_day=2.38/76d hit=0.541 :: (pre_tight == 1) and (pre_earn_conf_k == 6)
  E-dclose-d5.PREKP [pruned] long dclose->d5 n=2648 mean=29.0bps t=3.84 t_day=1.9/75d hit=0.537 :: (pre_tight == 1) and (pre_earn_pred_k == 6)
E-dopen-d1 [pruned] long dopen->d1 n=185942 mean=-11.0bps t=-20.43 t_day=-4.09/374d hit=0.474 :: True
E-dopen-d10 [pruned] long dopen->d10 n=185942 mean=-13.0bps t=-9.59 t_day=-0.67/18d hit=0.479 :: True
  E-dopen-d10.H52C [pruned] long dopen->d10 n=24855 mean=-9.0bps t=-3.0 t_day=-0.45/18d hit=0.487 :: (pre_tight == 1) and (pre_dist_hi252 >= -0.02)
E-dopen-d2 [pruned] long dopen->d2 n=185942 mean=-11.4bps t=-16.62 t_day=-3.31/374d hit=0.477 :: True
E-dopen-d5 [pruned] long dopen->d5 n=185942 mean=-12.2bps t=-12.29 t_day=-1.25/79d hit=0.48 :: True
```
