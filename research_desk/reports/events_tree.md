# Hypothesis tree

Nodes: 80 · tested in discovery: 80 · slices scanned by `split`: 367 · expected false 'promising' by chance at t>=2.0: ~10.3 (validation and holdout exist to catch these)

Status counts: promising 9, pruned 71

```
E-8k_101-d1-L [pruned] long evopen->d1 n=4087 mean=52.4bps t=0.76 t_day=0.78/374d hit=0.421 :: family == '8k_101'
E-8k_101-d1-S [pruned] short evopen->d1 n=4087 mean=-72.4bps t=-1.05 t_day=-1.08/374d hit=0.547 :: family == '8k_101'
E-8k_101-d10-L [pruned] long evopen->d10 n=4087 mean=375.3bps t=0.95 t_day=0.95/374d hit=0.406 :: family == '8k_101'
E-8k_101-d10-S [pruned] short evopen->d10 n=4087 mean=-395.3bps t=-1.0 t_day=-1.0/374d hit=0.581 :: family == '8k_101'
E-8k_101-d2-L [pruned] long evopen->d2 n=4087 mean=19.6bps t=0.33 t_day=0.33/374d hit=0.433 :: family == '8k_101'
E-8k_101-d2-S [pruned] short evopen->d2 n=4087 mean=-39.6bps t=-0.66 t_day=-0.66/374d hit=0.545 :: family == '8k_101'
E-8k_101-d5-L [pruned] long evopen->d5 n=4087 mean=39.5bps t=0.47 t_day=0.47/374d hit=0.416 :: family == '8k_101'
E-8k_101-d5-S [pruned] short evopen->d5 n=4087 mean=-59.5bps t=-0.71 t_day=-0.71/374d hit=0.569 :: family == '8k_101'
E-8k_101-eod-L [pruned] long evopen->eod n=4087 mean=-5.4bps t=-0.23 t_day=-0.24/374d hit=0.43 :: family == '8k_101'
E-8k_101-eod-S [pruned] short evopen->eod n=4087 mean=-14.6bps t=-0.62 t_day=-0.65/374d hit=0.522 :: family == '8k_101'
E-8k_502-d1-L [pruned] long evopen->d1 n=6284 mean=-36.8bps t=-4.43 t_day=-3.54/373d hit=0.439 :: family == '8k_502'
E-8k_502-d1-S [pruned] short evopen->d1 n=6284 mean=16.8bps t=2.03 t_day=1.62/373d hit=0.527 :: family == '8k_502'
  E-8k_502-d1-S.1 [promising] short evopen->d1 n=2124 mean=48.7bps t=3.15 t_day=2.9/368d hit=0.561 :: (family == '8k_502') and (pre_beta >= 1.3)
E-8k_502-d10-L [pruned] long evopen->d10 n=6284 mean=175.0bps t=0.7 t_day=0.69/373d hit=0.432 :: family == '8k_502'
E-8k_502-d10-S [pruned] short evopen->d10 n=6284 mean=-195.0bps t=-0.77 t_day=-0.77/373d hit=0.558 :: family == '8k_502'
E-8k_502-d2-L [pruned] long evopen->d2 n=6284 mean=-38.6bps t=-3.09 t_day=-2.46/373d hit=0.439 :: family == '8k_502'
E-8k_502-d2-S [pruned] short evopen->d2 n=6284 mean=18.6bps t=1.49 t_day=1.18/373d hit=0.533 :: family == '8k_502'
E-8k_502-d5-L [pruned] long evopen->d5 n=6284 mean=-42.6bps t=-1.94 t_day=-1.61/373d hit=0.44 :: family == '8k_502'
E-8k_502-d5-S [pruned] short evopen->d5 n=6284 mean=22.6bps t=1.03 t_day=0.86/373d hit=0.544 :: family == '8k_502'
E-8k_502-eod-L [pruned] long evopen->eod n=6284 mean=-25.5bps t=-3.93 t_day=-3.46/373d hit=0.436 :: family == '8k_502'
E-8k_502-eod-S [pruned] short evopen->eod n=6284 mean=5.5bps t=0.85 t_day=0.75/373d hit=0.518 :: family == '8k_502'
E-8k_801-d1-L [pruned] long evopen->d1 n=7928 mean=-26.2bps t=-1.18 t_day=-1.19/374d hit=0.434 :: family == '8k_801'
E-8k_801-d1-S [pruned] short evopen->d1 n=7928 mean=6.2bps t=0.28 t_day=0.28/374d hit=0.531 :: family == '8k_801'
E-8k_801-d10-L [pruned] long evopen->d10 n=7928 mean=-65.8bps t=-1.58 t_day=-1.54/374d hit=0.42 :: family == '8k_801'
E-8k_801-d10-S [pruned] short evopen->d10 n=7928 mean=45.8bps t=1.1 t_day=1.07/374d hit=0.566 :: family == '8k_801'
E-8k_801-d2-L [pruned] long evopen->d2 n=7928 mean=-45.5bps t=-3.62 t_day=-3.09/374d hit=0.442 :: family == '8k_801'
E-8k_801-d2-S [pruned] short evopen->d2 n=7928 mean=25.5bps t=2.03 t_day=1.73/374d hit=0.528 :: family == '8k_801'
  E-8k_801-d2-S.1 [promising] short evopen->d2 n=2655 mean=80.3bps t=3.25 t_day=3.03/370d hit=0.549 :: (family == '8k_801') and (pre_ema20_vs_50 < -0.01)
E-8k_801-d5-L [pruned] long evopen->d5 n=7928 mean=-39.3bps t=-1.07 t_day=-1.04/374d hit=0.442 :: family == '8k_801'
E-8k_801-d5-S [pruned] short evopen->d5 n=7928 mean=19.3bps t=0.53 t_day=0.51/374d hit=0.538 :: family == '8k_801'
E-8k_801-eod-L [pruned] long evopen->eod n=7928 mean=-25.5bps t=-2.19 t_day=-2.18/374d hit=0.439 :: family == '8k_801'
E-8k_801-eod-S [pruned] short evopen->eod n=7928 mean=5.5bps t=0.47 t_day=0.47/374d hit=0.515 :: family == '8k_801'
E-form4_buy-d1-L [pruned] long evopen->d1 n=3755 mean=42.6bps t=1.8 t_day=1.76/371d hit=0.479 :: family == 'form4_buy'
E-form4_buy-d1-S [pruned] short evopen->d1 n=3755 mean=-62.6bps t=-2.64 t_day=-2.58/371d hit=0.492 :: family == 'form4_buy'
E-form4_buy-d10-L [pruned] long evopen->d10 n=3755 mean=34.8bps t=1.44 t_day=1.19/371d hit=0.468 :: family == 'form4_buy'
E-form4_buy-d10-S [pruned] short evopen->d10 n=3755 mean=-54.8bps t=-2.27 t_day=-1.88/371d hit=0.522 :: family == 'form4_buy'
E-form4_buy-d2-L [pruned] long evopen->d2 n=3755 mean=56.6bps t=2.4 t_day=2.3/371d hit=0.48 :: family == 'form4_buy'
E-form4_buy-d2-S [pruned] short evopen->d2 n=3755 mean=-76.6bps t=-3.25 t_day=-3.11/371d hit=0.498 :: family == 'form4_buy'
E-form4_buy-d5-L [pruned] long evopen->d5 n=3755 mean=55.8bps t=2.23 t_day=2.04/371d hit=0.48 :: family == 'form4_buy'
  E-form4_buy-d5-L.1 [pruned] long evopen->d5 n=1480 mean=85.7bps t=1.81 t_day=1.87/356d hit=0.511 :: (family == 'form4_buy') and (ev_cluster == 1)
  E-form4_buy-d5-L.2 [pruned] long evopen->d5 n=2275 mean=36.4bps t=1.32 t_day=1.18/362d hit=0.46 :: (family == 'form4_buy') and (ev_cluster == 0)
E-form4_buy-d5-S [pruned] short evopen->d5 n=3755 mean=-75.8bps t=-3.03 t_day=-2.77/371d hit=0.507 :: family == 'form4_buy'
E-form4_buy-eod-L [pruned] long evopen->eod n=3755 mean=11.0bps t=1.57 t_day=1.31/371d hit=0.48 :: family == 'form4_buy'
E-form4_buy-eod-S [pruned] short evopen->eod n=3755 mean=-31.0bps t=-4.42 t_day=-3.68/371d hit=0.479 :: family == 'form4_buy'
E-nt-d1-L [pruned] long evopen->d1 n=387 mean=-99.7bps t=-1.19 t_day=-0.82/78d hit=0.442 :: family == 'nt'
E-nt-d1-S [pruned] short evopen->d1 n=387 mean=79.7bps t=0.95 t_day=0.65/78d hit=0.53 :: family == 'nt'
E-nt-d10-L [pruned] long evopen->d10 n=387 mean=-90.5bps t=-0.49 t_day=-0.41/78d hit=0.411 :: family == 'nt'
E-nt-d10-S [pruned] short evopen->d10 n=387 mean=70.5bps t=0.38 t_day=0.32/78d hit=0.576 :: family == 'nt'
E-nt-d2-L [pruned] long evopen->d2 n=387 mean=38.2bps t=0.37 t_day=0.28/78d hit=0.447 :: family == 'nt'
E-nt-d2-S [pruned] short evopen->d2 n=387 mean=-58.2bps t=-0.56 t_day=-0.42/78d hit=0.525 :: family == 'nt'
E-nt-d5-L [pruned] long evopen->d5 n=387 mean=-53.9bps t=-0.4 t_day=-0.45/78d hit=0.424 :: family == 'nt'
E-nt-d5-S [pruned] short evopen->d5 n=387 mean=33.9bps t=0.25 t_day=0.28/78d hit=0.556 :: family == 'nt'
  E-nt-d5-S.1 [pruned] short evopen->d5 n=192 mean=21.6bps t=0.14 t_day=0.12/44d hit=0.562 :: (family == 'nt') and (ev_nt_10k == 1)
E-nt-eod-L [pruned] long evopen->eod n=387 mean=-174.2bps t=-2.81 t_day=-1.85/78d hit=0.411 :: family == 'nt'
E-nt-eod-S [pruned] short evopen->eod n=387 mean=154.2bps t=2.49 t_day=1.64/78d hit=0.545 :: family == 'nt'
E-offering-d1-L [pruned] long evopen->d1 n=2685 mean=-96.1bps t=-4.65 t_day=-4.41/369d hit=0.424 :: family == 'offering'
E-offering-d1-S [promising] short evopen->d1 n=2685 mean=76.1bps t=3.68 t_day=3.49/369d hit=0.541 :: family == 'offering'
E-offering-d10-L [pruned] long evopen->d10 n=2685 mean=-159.3bps t=-1.78 t_day=-1.78/369d hit=0.395 :: family == 'offering'
E-offering-d10-S [pruned] short evopen->d10 n=2685 mean=139.3bps t=1.56 t_day=1.55/369d hit=0.592 :: family == 'offering'
E-offering-d2-L [pruned] long evopen->d2 n=2685 mean=-133.2bps t=-4.71 t_day=-4.45/369d hit=0.415 :: family == 'offering'
E-offering-d2-S [promising] short evopen->d2 n=2685 mean=113.2bps t=4.0 t_day=3.78/369d hit=0.562 :: family == 'offering'
  E-offering-d2-S.1 [promising] short evopen->d2 n=853 mean=343.3bps t=5.77 t_day=5.14/320d hit=0.638 :: (family == 'offering') and (pre_dist_hi252 < -0.5)
  E-offering-d2-S.2 [promising] short evopen->d2 n=924 mean=199.7bps t=4.54 t_day=4.46/316d hit=0.569 :: (family == 'offering') and (pre_gap_pct < -0.005)
  E-offering-d2-S.3 [promising] short evopen->d2 n=1332 mean=165.0bps t=4.33 t_day=4.07/350d hit=0.571 :: (family == 'offering') and (pre_above_ema50 == 0)
E-offering-d5-L [pruned] long evopen->d5 n=2685 mean=-80.4bps t=-0.77 t_day=-0.76/369d hit=0.403 :: family == 'offering'
E-offering-d5-S [pruned] short evopen->d5 n=2685 mean=60.4bps t=0.58 t_day=0.57/369d hit=0.579 :: family == 'offering'
E-offering-eod-L [pruned] long evopen->eod n=2685 mean=-55.3bps t=-3.94 t_day=-3.67/369d hit=0.418 :: family == 'offering'
E-offering-eod-S [promising] short evopen->eod n=2685 mean=35.3bps t=2.51 t_day=2.34/369d hit=0.536 :: family == 'offering'
E-sc13d-d1-L [pruned] long evopen->d1 n=432 mean=-38.8bps t=-0.7 t_day=-0.67/237d hit=0.463 :: family == 'sc13d'
E-sc13d-d1-S [pruned] short evopen->d1 n=432 mean=18.8bps t=0.34 t_day=0.32/237d hit=0.512 :: family == 'sc13d'
E-sc13d-d10-L [pruned] long evopen->d10 n=432 mean=-64.4bps t=-0.44 t_day=-0.42/237d hit=0.426 :: family == 'sc13d'
E-sc13d-d10-S [pruned] short evopen->d10 n=432 mean=44.4bps t=0.3 t_day=0.29/237d hit=0.569 :: family == 'sc13d'
E-sc13d-d2-L [pruned] long evopen->d2 n=432 mean=19.6bps t=0.24 t_day=0.23/237d hit=0.456 :: family == 'sc13d'
E-sc13d-d2-S [pruned] short evopen->d2 n=432 mean=-39.6bps t=-0.49 t_day=-0.47/237d hit=0.525 :: family == 'sc13d'
E-sc13d-d5-L [pruned] long evopen->d5 n=432 mean=-82.2bps t=-0.82 t_day=-0.77/237d hit=0.444 :: family == 'sc13d'
  E-sc13d-d5-L.1 [pruned] long evopen->d5 n=210 mean=225.4bps t=1.3 t_day=1.22/147d hit=0.448 :: (family == 'sc13d') and (pre_above_ema20 == 1)
E-sc13d-d5-S [pruned] short evopen->d5 n=432 mean=62.2bps t=0.62 t_day=0.58/237d hit=0.551 :: family == 'sc13d'
  E-sc13d-d5-S.1 [promising] short evopen->d5 n=220 mean=356.4bps t=3.45 t_day=3.45/160d hit=0.555 :: (family == 'sc13d') and (pre_above_ema20 == 0)
E-sc13d-eod-L [pruned] long evopen->eod n=432 mean=-5.7bps t=-0.14 t_day=-0.13/237d hit=0.477 :: family == 'sc13d'
E-sc13d-eod-S [pruned] short evopen->eod n=432 mean=-14.3bps t=-0.34 t_day=-0.33/237d hit=0.491 :: family == 'sc13d'
```
