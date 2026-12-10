# Hypothesis tree

Nodes: 8 · tested in discovery: 0 · expected false 'promising' by chance at t>=2.0: ~0.0

Status counts: proposed 8

```
R0 [proposed] with_gap open->eod n=- mean=-bps t=- hit=- :: True
R1 [proposed] with_gap close->d2 n=- mean=-bps t=- hit=- :: True
R2 [proposed] with_gap open->eod n=- mean=-bps t=- hit=- :: news_cat == 'earnings'
R3 [proposed] with_gap close->d5 n=- mean=-bps t=- hit=- :: news_cat == 'earnings'
R4 [proposed] against_gap open->eod n=- mean=-bps t=- hit=- :: news_cat == 'none'
R5 [proposed] with_gap or15->eod n=- mean=-bps t=- hit=- :: news_cat == 'analyst'
R6 [proposed] long close->d2 n=- mean=-bps t=- hit=- :: gap_pct >= 0.02 and pre_above_ema50 == 1 and pre_ema20_vs_50 > 0
R7 [proposed] long or15->eod n=- mean=-bps t=- hit=- :: gap_pct >= 0.02 and pre_open_above_vah == 1
```
