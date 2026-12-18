# Hypothesis tree

Nodes: 42 · tested in discovery: 42 · slices scanned by `split`: 345 · expected false 'promising' by chance at t>=2.0: ~8.9 (validation and holdout exist to catch these)

Status counts: failed_validation 4, holdout_fail 1, holdout_pass 8, parked 2, pruned 27

```
B-dclose-d1 [pruned] with_gap dclose->d1 n=33677 mean=-33.8bps t=-10.56 t_day=-2.67/374d hit=0.455 :: True
B-dclose-d10 [pruned] with_gap dclose->d10 n=33677 mean=-32.1bps t=-3.88 t_day=-1.86/18d hit=0.477 :: True
  B-dclose-d10.F [pruned] against_gap dclose->d10 n=33677 mean=12.1bps t=1.46 t_day=0.7/18d hit=0.51 :: True
B-dclose-d2 [pruned] with_gap dclose->d2 n=33677 mean=-27.3bps t=-6.52 t_day=-1.62/374d hit=0.47 :: True
  B-dclose-d2.F [pruned] against_gap dclose->d2 n=33677 mean=7.3bps t=1.74 t_day=0.43/374d hit=0.504 :: True
    B-dclose-d2.F.1 [failed_validation] against_gap dclose->d2 n=16504 mean=34.9bps t=5.83 t_day=2.44/374d hit=0.546 | val n=6029 27.5bps :: gap_dir > 0
      B-dclose-d2.F.1.1 [parked] against_gap dclose->d2 n=5501 mean=67.9bps t=7.1 t_day=5.22/358d hit=0.566 :: (gap_dir > 0) and (pre_avgvol20 < 1395169.1)
      B-dclose-d2.F.1.2 [failed_validation] against_gap dclose->d2 n=5496 mean=77.7bps t=4.99 t_day=2.85/364d hit=0.584 | val n=2561 48.0bps :: (gap_dir > 0) and (pre_prev_range_pct >= 0.0625)
      B-dclose-d2.F.1.3 [failed_validation] against_gap dclose->d2 n=2954 mean=77.2bps t=4.43 t_day=2.2/331d hit=0.591 | val n=1026 73.0bps :: (gap_dir > 0) and (d0_gap_held == 0.0)
B-dclose-d20 [pruned] with_gap dclose->d20 n=33676 mean=-10.7bps t=-0.93 t_day=-0.58/18d hit=0.486 :: True
B-dclose-d20.PEAD [pruned] with_gap dclose->d20 n=2267 mean=-87.0bps t=-3.42 t_day=-2.33/18d hit=0.447 :: (earn_8k == 1) and (gap_dir > 0)
  B-dclose-d20.PEAD.1 [pruned] with_gap dclose->d20 n=496 mean=-65.7bps t=-1.05 t_day=-1.33/18d hit=0.45 :: ((earn_8k == 1) and (gap_dir > 0)) and (d0_close_pos >= 0.8)
B-dclose-d5 [pruned] with_gap dclose->d5 n=33677 mean=-31.8bps t=-5.03 t_day=-2.02/79d hit=0.48 :: True
  B-dclose-d5.1 [pruned] with_gap dclose->d5 n=17173 mean=39.3bps t=4.33 t_day=1.65/79d hit=0.541 :: gap_dir < 0
    B-dclose-d5.1.1 [holdout_pass] with_gap dclose->d5 n=5723 mean=109.3bps t=7.7 t_day=3.03/79d hit=0.575 | val n=1717 235.9bps :: (gap_dir < 0) and (d0_ret_oc_with_gap < -0.0168)
    B-dclose-d5.1.2 [holdout_fail] with_gap dclose->d5 n=5729 mean=91.6bps t=6.34 t_day=2.4/79d hit=0.583 | val n=1283 251.9bps :: (gap_dir < 0) and (pre_ret5 < -0.0503)
    B-dclose-d5.1.3 [holdout_pass] with_gap dclose->d5 n=5724 mean=94.5bps t=5.82 t_day=4.34/79d hit=0.555 | val n=1113 251.3bps :: (gap_dir < 0) and (pre_avgvol20 < 1244979.4)
  B-dclose-d5.F [pruned] against_gap dclose->d5 n=33677 mean=11.8bps t=1.87 t_day=0.75/79d hit=0.505 :: True
    B-dclose-d5.F.1 [holdout_pass] against_gap dclose->d5 n=16504 mean=85.7bps t=9.82 t_day=3.95/79d hit=0.569 | val n=6029 103.9bps :: gap_dir > 0
B-dopen-d1 [pruned] with_gap dopen->d1 n=33677 mean=-47.3bps t=-10.94 t_day=-2.81/374d hit=0.442 :: True
  B-dopen-d1.F [pruned] against_gap dopen->d1 n=33677 mean=27.3bps t=6.31 t_day=1.62/374d hit=0.536 :: True
    B-dopen-d1.F.1 [pruned] against_gap dopen->d1 n=16504 mean=40.6bps t=6.33 t_day=1.99/374d hit=0.557 :: gap_dir > 0
    B-dopen-d1.F.2 [pruned] against_gap dopen->d1 n=17173 mean=14.5bps t=2.49 t_day=0.53/374d hit=0.515 :: gap_dir < 0
B-dopen-d10 [pruned] with_gap dopen->d10 n=33677 mean=-46.3bps t=-5.36 t_day=-2.07/18d hit=0.466 :: True
B-dopen-d2 [pruned] with_gap dopen->d2 n=33677 mean=-40.3bps t=-7.91 t_day=-2.27/374d hit=0.456 :: True
  B-dopen-d2.F [pruned] against_gap dopen->d2 n=33677 mean=20.3bps t=3.98 t_day=1.14/374d hit=0.524 :: True
    B-dopen-d2.F.1 [holdout_pass] against_gap dopen->d2 n=16504 mean=53.4bps t=7.08 t_day=3.23/374d hit=0.557 | val n=6029 55.7bps :: gap_dir > 0
B-dopen-d20 [pruned] with_gap dopen->d20 n=33676 mean=-26.8bps t=-2.28 t_day=-1.36/18d hit=0.477 :: True
  B-dopen-d20.F [pruned] against_gap dopen->d20 n=33676 mean=6.8bps t=0.58 t_day=0.34/18d hit=0.513 :: True
B-dopen-d5 [pruned] with_gap dopen->d5 n=33677 mean=-45.1bps t=-6.69 t_day=-3.31/79d hit=0.469 :: True
  B-dopen-d5.1 [pruned] with_gap dopen->d5 n=17173 mean=31.0bps t=3.31 t_day=1.35/79d hit=0.525 :: gap_dir < 0
  B-dopen-d5.F [pruned] against_gap dopen->d5 n=33677 mean=25.1bps t=3.72 t_day=1.84/79d hit=0.517 :: True
    B-dopen-d5.F.1 [holdout_pass] against_gap dopen->d5 n=16504 mean=104.3bps t=10.76 t_day=4.35/79d hit=0.575 | val n=6029 124.3bps :: gap_dir > 0
      B-dopen-d5.F.1.E0 [holdout_pass] against_gap dopen->d5 n=9747 mean=141.6bps t=10.53 t_day=4.19/79d hit=0.605 | val n=3365 143.3bps :: (gap_dir > 0) and (earn_8k == 0)
      B-dopen-d5.F.1.H52 [failed_validation] against_gap dopen->d5 n=764 mean=126.2bps t=3.53 t_day=2.7/78d hit=0.555 | val n=424 -83.5bps :: (gap_dir > 0) and (((1 + gap_pct) * (1 + pre_dist_hi252) < 1) and ((1 + gap_pct) * (1 + pre_dist_hi252) >= 0.97))
      B-dopen-d5.F.1.HC [parked] against_gap dopen->d5 n=1650 mean=194.8bps t=5.11 t_day=3.53/79d hit=0.589 :: (gap_dir > 0) and (sector == 'XLV')
      B-dopen-d5.F.1.R20 [holdout_pass] against_gap dopen->d5 n=5500 mean=185.2bps t=8.19 t_day=3.88/79d hit=0.605 | val n=2706 182.6bps :: (gap_dir > 0) and (pre_ret20 >= 0.0701)
      B-dopen-d5.F.1.TO [holdout_pass] against_gap dopen->d5 n=4096 mean=202.0bps t=6.82 t_day=3.26/79d hit=0.606 | val n=2582 184.4bps :: (gap_dir > 0) and (pre_turnover20 >= 0.02285)
B-dopen-eod [pruned] with_gap dopen->eod n=33677 mean=-24.0bps t=-7.74 t_day=-1.71/374d hit=0.45 :: True
  B-dopen-eod.F [pruned] against_gap dopen->eod n=33677 mean=4.0bps t=1.3 t_day=0.29/374d hit=0.518 :: True
    B-dopen-eod.F.1 [pruned] against_gap dopen->eod n=16504 mean=8.1bps t=1.75 t_day=0.83/374d hit=0.528 :: gap_dir > 0
    B-dopen-eod.F.2 [pruned] against_gap dopen->eod n=17173 mean=0.2bps t=0.04 t_day=0.01/374d hit=0.508 :: gap_dir < 0
```
