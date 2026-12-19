# Hypothesis tree

Nodes: 12 · tested in discovery: 12 · slices scanned by `split`: 9 · expected false 'promising' by chance at t>=2.0: ~0.5 (validation and holdout exist to catch these)

Status counts: pruned 12

```
E-dclose-d1 [pruned] long dclose->d1 n=185942 mean=-10.4bps t=-24.65 t_day=-5.06/374d hit=0.467 :: True
E-dclose-d10 [pruned] long dclose->d10 n=185942 mean=-12.3bps t=-9.4 t_day=-0.67/18d hit=0.479 :: True
  E-dclose-d10.PEAD [pruned] long dclose->d10 n=715 mean=-18.3bps t=-0.93 t_day=-0.77/18d hit=0.476 :: (pre_tight == 1) and (earn_8k == 1) and (d0_ret >= 0.04)
  E-dclose-d10.PEADm [pruned] long dclose->d10 n=657 mean=7.3bps t=0.29 t_day=0.23/18d hit=0.481 :: (pre_tight == 1) and (earn_8k == 1) and (d0_ret <= -0.04)
E-dclose-d2 [pruned] long dclose->d2 n=185942 mean=-10.7bps t=-18.02 t_day=-3.67/374d hit=0.475 :: True
E-dclose-d5 [pruned] long dclose->d5 n=185942 mean=-11.6bps t=-12.4 t_day=-1.33/79d hit=0.479 :: True
  E-dclose-d5.PEAD [pruned] long dclose->d5 n=715 mean=-27.0bps t=-1.85 t_day=-1.72/73d hit=0.441 :: (pre_tight == 1) and (earn_8k == 1) and (d0_ret >= 0.04)
  E-dclose-d5.PEADm [pruned] long dclose->d5 n=657 mean=-15.7bps t=-0.91 t_day=-0.77/72d hit=0.47 :: (pre_tight == 1) and (earn_8k == 1) and (d0_ret <= -0.04)
E-dopen-d1 [pruned] long dopen->d1 n=185942 mean=-11.0bps t=-20.43 t_day=-4.09/374d hit=0.474 :: True
E-dopen-d10 [pruned] long dopen->d10 n=185942 mean=-13.0bps t=-9.59 t_day=-0.67/18d hit=0.479 :: True
E-dopen-d2 [pruned] long dopen->d2 n=185942 mean=-11.4bps t=-16.62 t_day=-3.31/374d hit=0.477 :: True
E-dopen-d5 [pruned] long dopen->d5 n=185942 mean=-12.2bps t=-12.29 t_day=-1.25/79d hit=0.48 :: True
```
