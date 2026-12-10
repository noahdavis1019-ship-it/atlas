# Hypothesis tree

Nodes: 8 · tested in discovery: 8 · expected false 'promising' by chance at t>=2.0: ~0.2

Status counts: pruned 5, too_few 3

```
R0 [pruned] with_gap open->eod n=5987 mean=0.4bps t=0.11 hit=0.499 :: True
R1 [pruned] with_gap close->d2 n=5987 mean=-26.3bps t=-4.63 hit=0.466 :: True
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- hit=- :: news_cat == 'earnings'
R4 [pruned] against_gap open->eod n=5987 mean=-20.4bps t=-5.13 hit=0.472 :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=1711 mean=6.5bps t=0.58 hit=0.49 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=2919 mean=-13.6bps t=-2.95 hit=0.481 :: gap_pct >= 0.02 and pre_open_above_vah == 1
```
