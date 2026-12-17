# P-dopen-eod.M: metal gap continuation, open to close

Note written 2026-12-17 by the swing/macro desk at the head of desk's request. The node in
`tree/proxy_nodes.json` has been evaluated and is not edited, so this file is its note.

**Rule:** on GLD and SLV (futures proxies for GC and SI), trade in the direction of the
opening gap and exit at the close. Returns are net of each row's futures cost (cost_bps).

| Window | Mean (bps) | t_day |
|---|---|---|
| Discovery | +7.8 | 2.05 (n=748) |
| Validation | +12.4 | 1.59 |
| Holdout | +6.8 | 0.73 (n=482) |

**Status:** positive in all three windows, but too thin to trade. Holdout t_day is below
the QC bar of 1, so this stays out of QC.

**Next:** re-check once a year of new data is in. The vehicle if it ever clears the bar
is GC/SI futures, open to close.

**Caveat:** found in a 50-slice first look at the proxy table, where about one false
t >= 2 was expected.
