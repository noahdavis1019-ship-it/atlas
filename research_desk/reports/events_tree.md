# Hypothesis tree

Nodes: 80 · tested in discovery: 80 · slices scanned by `split`: 367 · expected false 'promising' by chance at t>=2.0: ~10.3 (validation and holdout exist to catch these)

Status counts: promising 14, pruned 66

```
E-8k_101-d1-L [pruned] long evopen->d1 n=3503 mean=-59.8bps t=-4.94 t_day=-4.39/374d hit=0.429 :: family == '8k_101'
E-8k_101-d1-S [promising] short evopen->d1 n=3503 mean=39.8bps t=3.29 t_day=2.92/374d hit=0.537 :: family == '8k_101'
E-8k_101-d10-L [pruned] long evopen->d10 n=3503 mean=-140.2bps t=-4.82 t_day=-4.59/374d hit=0.415 :: family == '8k_101'
E-8k_101-d10-S [promising] short evopen->d10 n=3503 mean=120.2bps t=4.13 t_day=3.93/374d hit=0.57 :: family == '8k_101'
E-8k_101-d2-L [pruned] long evopen->d2 n=3503 mean=-66.5bps t=-4.28 t_day=-3.9/374d hit=0.438 :: family == '8k_101'
E-8k_101-d2-S [promising] short evopen->d2 n=3503 mean=46.5bps t=2.99 t_day=2.73/374d hit=0.539 :: family == '8k_101'
E-8k_101-d5-L [pruned] long evopen->d5 n=3503 mean=-69.0bps t=-1.75 t_day=-1.73/374d hit=0.423 :: family == '8k_101'
E-8k_101-d5-S [pruned] short evopen->d5 n=3503 mean=49.0bps t=1.24 t_day=1.23/374d hit=0.561 :: family == '8k_101'
E-8k_101-eod-L [pruned] long evopen->eod n=3503 mean=-33.2bps t=-3.96 t_day=-3.6/374d hit=0.436 :: family == '8k_101'
E-8k_101-eod-S [pruned] short evopen->eod n=3503 mean=13.2bps t=1.58 t_day=1.44/374d hit=0.51 :: family == '8k_101'
E-8k_502-d1-L [pruned] long evopen->d1 n=5787 mean=-38.6bps t=-5.95 t_day=-4.7/373d hit=0.442 :: family == '8k_502'
E-8k_502-d1-S [promising] short evopen->d1 n=5787 mean=18.6bps t=2.87 t_day=2.26/373d hit=0.521 :: family == '8k_502'
  E-8k_502-d1-S.1 [promising] short evopen->d1 n=1852 mean=42.7bps t=2.96 t_day=2.73/363d hit=0.553 :: (family == '8k_502') and (pre_beta >= 1.3)
E-8k_502-d10-L [pruned] long evopen->d10 n=5787 mean=-87.2bps t=-6.1 t_day=-5.03/373d hit=0.436 :: family == '8k_502'
E-8k_502-d10-S [pruned] short evopen->d10 n=5787 mean=67.2bps t=4.7 t_day=3.88/373d hit=0.552 :: family == '8k_502'
E-8k_502-d2-L [pruned] long evopen->d2 n=5787 mean=-39.9bps t=-4.78 t_day=-3.82/373d hit=0.442 :: family == '8k_502'
E-8k_502-d2-S [pruned] short evopen->d2 n=5787 mean=19.9bps t=2.39 t_day=1.91/373d hit=0.528 :: family == '8k_502'
E-8k_502-d5-L [pruned] long evopen->d5 n=5787 mean=-61.2bps t=-5.62 t_day=-4.56/373d hit=0.446 :: family == '8k_502'
E-8k_502-d5-S [promising] short evopen->d5 n=5787 mean=41.2bps t=3.78 t_day=3.07/373d hit=0.537 :: family == '8k_502'
E-8k_502-eod-L [pruned] long evopen->eod n=5787 mean=-31.0bps t=-7.09 t_day=-5.88/373d hit=0.436 :: family == '8k_502'
E-8k_502-eod-S [promising] short evopen->eod n=5787 mean=11.0bps t=2.51 t_day=2.08/373d hit=0.514 :: family == '8k_502'
E-8k_801-d1-L [pruned] long evopen->d1 n=7057 mean=-36.1bps t=-5.06 t_day=-4.34/373d hit=0.444 :: family == '8k_801'
E-8k_801-d1-S [pruned] short evopen->d1 n=7057 mean=16.1bps t=2.26 t_day=1.94/373d hit=0.52 :: family == '8k_801'
E-8k_801-d10-L [pruned] long evopen->d10 n=7057 mean=-104.0bps t=-6.94 t_day=-5.7/373d hit=0.425 :: family == '8k_801'
E-8k_801-d10-S [promising] short evopen->d10 n=7057 mean=84.0bps t=5.61 t_day=4.61/373d hit=0.559 :: family == '8k_801'
E-8k_801-d2-L [pruned] long evopen->d2 n=7057 mean=-39.6bps t=-4.24 t_day=-3.56/373d hit=0.443 :: family == '8k_801'
E-8k_801-d2-S [pruned] short evopen->d2 n=7057 mean=19.6bps t=2.1 t_day=1.76/373d hit=0.525 :: family == '8k_801'
  E-8k_801-d2-S.1 [pruned] short evopen->d2 n=2126 mean=34.1bps t=1.62 t_day=1.51/364d hit=0.532 :: (family == '8k_801') and (pre_ema20_vs_50 < -0.01)
E-8k_801-d5-L [pruned] long evopen->d5 n=7057 mean=-57.0bps t=-4.38 t_day=-3.82/373d hit=0.445 :: family == '8k_801'
E-8k_801-d5-S [promising] short evopen->d5 n=7057 mean=37.0bps t=2.84 t_day=2.48/373d hit=0.533 :: family == '8k_801'
E-8k_801-eod-L [pruned] long evopen->eod n=7057 mean=-22.2bps t=-4.07 t_day=-3.6/373d hit=0.45 :: family == '8k_801'
E-8k_801-eod-S [pruned] short evopen->eod n=7057 mean=2.2bps t=0.41 t_day=0.36/373d hit=0.5 :: family == '8k_801'
E-form4_buy-d1-L [pruned] long evopen->d1 n=3211 mean=-0.2bps t=-0.02 t_day=-0.02/370d hit=0.471 :: family == 'form4_buy'
E-form4_buy-d1-S [pruned] short evopen->d1 n=3211 mean=-19.8bps t=-2.43 t_day=-2.01/370d hit=0.496 :: family == 'form4_buy'
E-form4_buy-d10-L [pruned] long evopen->d10 n=3211 mean=1.2bps t=0.08 t_day=0.06/370d hit=0.471 :: family == 'form4_buy'
E-form4_buy-d10-S [pruned] short evopen->d10 n=3211 mean=-21.2bps t=-1.3 t_day=-0.98/370d hit=0.517 :: family == 'form4_buy'
E-form4_buy-d2-L [pruned] long evopen->d2 n=3211 mean=0.1bps t=0.01 t_day=0.01/370d hit=0.47 :: family == 'form4_buy'
E-form4_buy-d2-S [pruned] short evopen->d2 n=3211 mean=-20.1bps t=-2.16 t_day=-1.69/370d hit=0.506 :: family == 'form4_buy'
E-form4_buy-d5-L [pruned] long evopen->d5 n=3211 mean=10.7bps t=0.83 t_day=0.65/370d hit=0.478 :: family == 'form4_buy'
  E-form4_buy-d5-L.1 [pruned] long evopen->d5 n=1247 mean=54.3bps t=2.52 t_day=2.22/346d hit=0.515 :: (family == 'form4_buy') and (ev_cluster == 1)
  E-form4_buy-d5-L.2 [pruned] long evopen->d5 n=1964 mean=-17.0bps t=-1.07 t_day=-0.95/360d hit=0.454 :: (family == 'form4_buy') and (ev_cluster == 0)
E-form4_buy-d5-S [pruned] short evopen->d5 n=3211 mean=-30.7bps t=-2.39 t_day=-1.86/370d hit=0.507 :: family == 'form4_buy'
E-form4_buy-eod-L [pruned] long evopen->eod n=3211 mean=-1.3bps t=-0.23 t_day=-0.19/370d hit=0.473 :: family == 'form4_buy'
E-form4_buy-eod-S [pruned] short evopen->eod n=3211 mean=-18.7bps t=-3.36 t_day=-2.78/370d hit=0.481 :: family == 'form4_buy'
E-nt-d1-L [pruned] long evopen->d1 n=170 mean=-161.1bps t=-1.92 t_day=-1.9/63d hit=0.429 :: family == 'nt'
E-nt-d1-S [pruned] short evopen->d1 n=170 mean=141.1bps t=1.68 t_day=1.66/63d hit=0.512 :: family == 'nt'
E-nt-d10-L [pruned] long evopen->d10 n=170 mean=-65.3bps t=-0.41 t_day=-0.36/63d hit=0.476 :: family == 'nt'
E-nt-d10-S [pruned] short evopen->d10 n=170 mean=45.3bps t=0.28 t_day=0.25/63d hit=0.5 :: family == 'nt'
E-nt-d2-L [pruned] long evopen->d2 n=170 mean=-90.7bps t=-0.84 t_day=-0.76/63d hit=0.424 :: family == 'nt'
E-nt-d2-S [pruned] short evopen->d2 n=170 mean=70.7bps t=0.66 t_day=0.59/63d hit=0.529 :: family == 'nt'
E-nt-d5-L [pruned] long evopen->d5 n=170 mean=-31.9bps t=-0.26 t_day=-0.28/63d hit=0.482 :: family == 'nt'
E-nt-d5-S [pruned] short evopen->d5 n=170 mean=11.9bps t=0.1 t_day=0.1/63d hit=0.476 :: family == 'nt'
  E-nt-d5-S.1 [pruned] short evopen->d5 n=88 mean=-50.3bps t=-0.35 t_day=-0.36/33d hit=0.489 :: (family == 'nt') and (ev_nt_10k == 1)
E-nt-eod-L [pruned] long evopen->eod n=170 mean=-120.9bps t=-2.69 t_day=-2.49/63d hit=0.371 :: family == 'nt'
E-nt-eod-S [promising] short evopen->eod n=170 mean=100.9bps t=2.25 t_day=2.07/63d hit=0.535 :: family == 'nt'
E-offering-d1-L [pruned] long evopen->d1 n=1851 mean=-43.5bps t=-2.62 t_day=-2.59/363d hit=0.443 :: family == 'offering'
E-offering-d1-S [pruned] short evopen->d1 n=1851 mean=23.5bps t=1.41 t_day=1.4/363d hit=0.516 :: family == 'offering'
E-offering-d10-L [pruned] long evopen->d10 n=1851 mean=-151.7bps t=-3.88 t_day=-3.58/363d hit=0.431 :: family == 'offering'
E-offering-d10-S [promising] short evopen->d10 n=1851 mean=131.7bps t=3.37 t_day=3.1/363d hit=0.553 :: family == 'offering'
E-offering-d2-L [pruned] long evopen->d2 n=1851 mean=-68.5bps t=-3.1 t_day=-2.92/363d hit=0.439 :: family == 'offering'
E-offering-d2-S [pruned] short evopen->d2 n=1851 mean=48.5bps t=2.2 t_day=2.07/363d hit=0.531 :: family == 'offering'
  E-offering-d2-S.1 [promising] short evopen->d2 n=198 mean=331.6bps t=3.08 t_day=2.92/146d hit=0.616 :: (family == 'offering') and (pre_dist_hi252 < -0.5)
  E-offering-d2-S.2 [promising] short evopen->d2 n=540 mean=125.5bps t=3.11 t_day=3.14/249d hit=0.544 :: (family == 'offering') and (pre_gap_pct < -0.005)
  E-offering-d2-S.3 [pruned] short evopen->d2 n=735 mean=54.3bps t=1.4 t_day=1.37/300d hit=0.518 :: (family == 'offering') and (pre_above_ema50 == 0)
E-offering-d5-L [pruned] long evopen->d5 n=1851 mean=-109.9bps t=-3.76 t_day=-3.41/363d hit=0.439 :: family == 'offering'
E-offering-d5-S [promising] short evopen->d5 n=1851 mean=89.9bps t=3.08 t_day=2.79/363d hit=0.538 :: family == 'offering'
E-offering-eod-L [pruned] long evopen->eod n=1851 mean=-22.4bps t=-1.89 t_day=-1.88/363d hit=0.433 :: family == 'offering'
E-offering-eod-S [pruned] short evopen->eod n=1851 mean=2.4bps t=0.21 t_day=0.2/363d hit=0.507 :: family == 'offering'
E-sc13d-d1-L [pruned] long evopen->d1 n=279 mean=-66.6bps t=-1.17 t_day=-1.13/169d hit=0.466 :: family == 'sc13d'
E-sc13d-d1-S [pruned] short evopen->d1 n=279 mean=46.6bps t=0.82 t_day=0.79/169d hit=0.505 :: family == 'sc13d'
E-sc13d-d10-L [pruned] long evopen->d10 n=279 mean=86.0bps t=0.44 t_day=0.42/169d hit=0.441 :: family == 'sc13d'
E-sc13d-d10-S [pruned] short evopen->d10 n=279 mean=-106.0bps t=-0.54 t_day=-0.52/169d hit=0.552 :: family == 'sc13d'
E-sc13d-d2-L [pruned] long evopen->d2 n=279 mean=-29.5bps t=-0.39 t_day=-0.36/169d hit=0.466 :: family == 'sc13d'
E-sc13d-d2-S [pruned] short evopen->d2 n=279 mean=9.5bps t=0.13 t_day=0.12/169d hit=0.516 :: family == 'sc13d'
E-sc13d-d5-L [pruned] long evopen->d5 n=279 mean=-12.7bps t=-0.11 t_day=-0.1/169d hit=0.473 :: family == 'sc13d'
  E-sc13d-d5-L.1 [pruned] long evopen->d5 n=150 mean=113.9bps t=0.59 t_day=0.54/110d hit=0.453 :: (family == 'sc13d') and (pre_above_ema20 == 1)
E-sc13d-d5-S [pruned] short evopen->d5 n=279 mean=-7.3bps t=-0.06 t_day=-0.06/169d hit=0.523 :: family == 'sc13d'
  E-sc13d-d5-S.1 [pruned] short evopen->d5 n=129 mean=139.8bps t=1.43 t_day=1.39/97d hit=0.504 :: (family == 'sc13d') and (pre_above_ema20 == 0)
E-sc13d-eod-L [pruned] long evopen->eod n=279 mean=-20.0bps t=-0.42 t_day=-0.4/169d hit=0.455 :: family == 'sc13d'
E-sc13d-eod-S [pruned] short evopen->eod n=279 mean=-0.0bps t=-0.0 t_day=-0.0/169d hit=0.502 :: family == 'sc13d'
```
