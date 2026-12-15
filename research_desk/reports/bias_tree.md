# Hypothesis tree

Nodes: 20 · tested in discovery: 20 · slices scanned by `split`: 40 · expected false 'promising' by chance at t>=2.0: ~1.4 (validation and holdout exist to catch these)

Status counts: promising 2, pruned 18

```
B-dclose-d1 [pruned] with_gap dclose->d1 n=35165 mean=-32.9bps t=-9.52 t_day=-2.67/374d hit=0.457 :: True
B-dclose-d10 [pruned] with_gap dclose->d10 n=35165 mean=-21.5bps t=-2.38 t_day=-1.31/18d hit=0.479 :: True
  B-dclose-d10.F [pruned] against_gap dclose->d10 n=35165 mean=1.5bps t=0.17 t_day=0.09/18d hit=0.508 :: True
B-dclose-d2 [pruned] with_gap dclose->d2 n=35165 mean=-24.8bps t=-5.33 t_day=-1.52/374d hit=0.472 :: True
B-dclose-d20 [pruned] with_gap dclose->d20 n=35164 mean=2.8bps t=0.24 t_day=0.16/18d hit=0.489 :: True
B-dclose-d5 [pruned] with_gap dclose->d5 n=35165 mean=-25.3bps t=-3.67 t_day=-1.57/79d hit=0.481 :: True
  B-dclose-d5.F [pruned] against_gap dclose->d5 n=35165 mean=5.3bps t=0.77 t_day=0.33/79d hit=0.504 :: True
    B-dclose-d5.F.1 [promising] against_gap dclose->d5 n=17178 mean=110.9bps t=11.51 t_day=4.46/79d hit=0.577 :: gap_dir > 0
B-dopen-d1 [pruned] with_gap dopen->d1 n=35165 mean=-46.2bps t=-9.83 t_day=-2.83/374d hit=0.444 :: True
  B-dopen-d1.F [pruned] against_gap dopen->d1 n=35165 mean=26.2bps t=5.57 t_day=1.6/374d hit=0.534 :: True
B-dopen-d10 [pruned] with_gap dopen->d10 n=35165 mean=-35.3bps t=-3.74 t_day=-1.62/18d hit=0.468 :: True
B-dopen-d2 [pruned] with_gap dopen->d2 n=35165 mean=-37.7bps t=-6.68 t_day=-2.21/374d hit=0.458 :: True
  B-dopen-d2.F [pruned] against_gap dopen->d2 n=35165 mean=17.7bps t=3.14 t_day=1.04/374d hit=0.523 :: True
B-dopen-d20 [pruned] with_gap dopen->d20 n=35164 mean=-13.6bps t=-1.13 t_day=-0.77/18d hit=0.48 :: True
  B-dopen-d20.F [pruned] against_gap dopen->d20 n=35164 mean=-6.4bps t=-0.53 t_day=-0.36/18d hit=0.511 :: True
B-dopen-d5 [pruned] with_gap dopen->d5 n=35165 mean=-38.2bps t=-5.06 t_day=-2.71/79d hit=0.47 :: True
  B-dopen-d5.F [pruned] against_gap dopen->d5 n=35165 mean=18.2bps t=2.41 t_day=1.29/79d hit=0.516 :: True
    B-dopen-d5.F.1 [promising] against_gap dopen->d5 n=17178 mean=136.1bps t=12.29 t_day=4.95/79d hit=0.582 :: gap_dir > 0
B-dopen-eod [pruned] with_gap dopen->eod n=35165 mean=-23.8bps t=-6.9 t_day=-1.73/374d hit=0.451 :: True
  B-dopen-eod.F [pruned] against_gap dopen->eod n=35165 mean=3.8bps t=1.11 t_day=0.28/374d hit=0.518 :: True
```
