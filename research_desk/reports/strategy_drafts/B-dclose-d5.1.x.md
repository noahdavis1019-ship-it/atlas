# B-dclose-d5.1.1 / B-dclose-d5.1.3: holdout pass on mean only; edge faded in 2026; not sent to QC

Written 2026-12-17 by the swing lane. The nodes in `tree/bias_nodes.json` are evaluated and
are not edited; this file is their status note (coordinator, 2026-12-16; GAMEPLAN 54e0268).

Both nodes short gap-downs at the close and hold 5 sessions. Numbers are net of 10 bps,
SPY-adjusted.

| Node | Condition | Discovery | Validation | Holdout |
|---|---|---|---|---|
| B-dclose-d5.1.1 | open-to-close with the gap < -1.7% | +109.3, t_day 3.03, n=5,723 | +235.9, t_day 2.39, n=1,717 | +15.7, t_day 0.21, n=5,911 |
| B-dclose-d5.1.3 | 20-day volume < 1.24M shares | +94.5, t_day 4.34, n=5,724 | +251.3, t_day 2.71, n=1,113 | +3.3, t_day 0.07, n=4,325 (median -13.5) |
| B-dclose-d5.1.2 (sibling) | prior week < -5% | +91.6 | +251.9 | -61.6 (holdout_fail) |

- **Status:** holdout pass on the mean only. The edge faded in 2026: holdout t_day is
  below 1 (GAMEPLAN rule). Not sent to QC.
- **No children** under these nodes.
- **Reading:** gap-down continuation was strong through 2025 and is about zero in 2026.
