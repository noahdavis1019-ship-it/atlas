# Hypothesis tree

Nodes: 8 · tested in discovery: 8 · expected false 'promising' by chance at t>=2.0: ~0.2

Status counts: pruned 5, too_few 3

```
R0 [pruned] with_gap open->eod n=5998 mean=-17.0bps t=-4.25 hit=0.455 :: True
R1 [pruned] with_gap close->d2 n=5998 mean=-19.1bps t=-3.4 hit=0.479 :: True
R2 [too_few] with_gap open->eod n=0 mean=-bps t=- hit=- :: news_cat == 'earnings'
R3 [too_few] with_gap close->d5 n=0 mean=-bps t=- hit=- :: news_cat == 'earnings'
R4 [pruned] against_gap open->eod n=5998 mean=-3.0bps t=-0.75 hit=0.514 :: news_cat == 'none'
R5 [too_few] with_gap or15->eod n=0 mean=-bps t=- hit=- :: news_cat == 'analyst'
R6 [pruned] long close->d2 n=1697 mean=7.2bps t=0.65 hit=0.503 :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [pruned] long or15->eod n=3106 mean=-15.6bps t=-3.55 hit=0.477 :: gap_pct >= 0.02 and pre_open_above_vah == 1
```
