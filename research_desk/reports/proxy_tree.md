# Hypothesis tree

Nodes: 15 · tested in discovery: 12 · slices scanned by `split`: 176 · expected false 'promising' by chance at t>=2.0: ~4.3 (validation and holdout exist to catch these)

Status counts: holdout_pass 1, invalid 3, pruned 11

```
P-dclose-d1 [pruned] with_gap dclose->d1 n=3366 mean=5.3bps t=1.66 t_day=1.28/374d hit=0.504 :: True
P-dclose-d10 [pruned] with_gap dclose->d10 n=3366 mean=-2.9bps t=-0.31 t_day=-0.32/18d hit=0.505 :: True
P-dclose-d2 [pruned] with_gap dclose->d2 n=3366 mean=6.5bps t=1.5 t_day=1.24/374d hit=0.508 :: True
P-dclose-d20 [pruned] with_gap dclose->d20 n=3366 mean=2.9bps t=0.24 t_day=0.22/18d hit=0.519 :: True
P-dclose-d5 [pruned] with_gap dclose->d5 n=3366 mean=7.5bps t=1.11 t_day=0.91/79d hit=0.517 :: True
P-dopen-d1 [pruned] with_gap dopen->d1 n=3366 mean=2.5bps t=0.69 t_day=0.57/374d hit=0.51 :: True
P-dopen-d10 [pruned] with_gap dopen->d10 n=3366 mean=-5.7bps t=-0.61 t_day=-0.56/18d hit=0.501 :: True
P-dopen-d2 [pruned] with_gap dopen->d2 n=3366 mean=3.7bps t=0.77 t_day=0.64/374d hit=0.512 :: True
P-dopen-d20 [pruned] with_gap dopen->d20 n=3366 mean=0.1bps t=0.0 t_day=0.0/18d hit=0.51 :: True
P-dopen-d5 [pruned] with_gap dopen->d5 n=3366 mean=4.8bps t=0.69 t_day=0.58/79d hit=0.509 :: True
P-dopen-eod [pruned] with_gap dopen->eod n=3366 mean=-4.1bps t=-1.9 t_day=-1.29/374d hit=0.496 :: True
  P-dopen-eod.M [holdout_pass] with_gap dopen->eod n=748 mean=7.8bps t=2.41 t_day=2.05/374d hit=0.533 | val n=256 12.4bps :: pre_group == 'metal'
P-rsi2-d1 [invalid] long dclose->d1 n=- mean=-bps t=- t_day=-/-d hit=- :: (d0_rsi2 < 10) and (d0_above_sma200 == 1)
P-rsi2-d2 [invalid] long dclose->d2 n=- mean=-bps t=- t_day=-/-d hit=- :: (d0_rsi2 < 10) and (d0_above_sma200 == 1)
P-rsi2-d5 [invalid] long dclose->d5 n=- mean=-bps t=- t_day=-/-d hit=- :: (d0_rsi2 < 10) and (d0_above_sma200 == 1)
```
