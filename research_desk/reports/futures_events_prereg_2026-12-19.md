# Intraday desk: scheduled supply / flow events in non-equity futures. Pre-registration, 2026-12-19

**Status:** for head-of-desk review. Nothing has run.

**Window and gates.** Discovery 2024-01-02..2025-06-30, the desk's window. Gates unchanged: n >= 30,
t_day >= 2 (date-clustered), both halves > 0 (split 2024-09-15), ex-crash > 0 with t >= 2
(2025-03/04 removed), and better than the control.

**Costs.** `config.FUTURES_EVENT_COST_BPS`: one tick plus fees per round trip, micro where the
vehicle is the micro.

**Output.** Verdicts are computed inside QC and written to runtime statistics, as in the
options-bias screen.

**Continuous contracts.** Front month, rolled by QC on open interest.

**Prior work.** A grep of `qc/` and `reports/` found nothing on Treasury auctions, EIA, the WM/R fix
or the LBMA fix. `edge_rsi2_metals` was a daily RSI test on gold, a different mechanism.

**Multiple testing.** 7 rules run (T1, T2, E1, E2, G1, R1, N1), plus 1 dropped (F1). About 0.2 chance
passes expected.

## Power check, before any data

| Family | Events in discovery | Status |
|---|---|---|
| Treasury coupon supply: nominal 2/3/5/7/10/20/30-year auctions, 2024-01..2025-06 | 126 auctions on 122 days, in 54 clusters (auctions within 3 calendar days are one cluster) | powered |
| EIA crude (WPSR, Wed 10:30 ET; holiday weeks excluded, see below) | about 65 | powered |
| EIA natural gas storage (Thu 10:30 ET; holiday weeks excluded) | about 70 | powered |
| LBMA gold PM auction (15:00 London, every UK business day) | about 370 | powered |
| Commodity-index roll (GSCI, business days 5-9 each month) | 90 days in 18 rolls | powered by days, one trade per roll |
| FX month-end WM/R 4pm fix in 6E | 18 month-ends | **underpowered: dropped before running** |
| Month-end Treasury index extension (own idea) | 18 | **underpowered: not pitched** |

**Event dates.** Treasury dates come from TreasuryDirect's auction API, saved as
`catalysts/treasury_auctions.csv`; TIPS and FRNs are excluded. EIA days are Wednesdays (crude) and
Thursdays (gas), minus weeks with a US federal holiday from Monday to the release day, when EIA
shifts the release. The holidays are hard-coded from OPM's 2024-25 lists, plus 2025-01-09 (national
day of mourning). LBMA 15:00 London is converted to ET per date, which handles the DST mismatch
weeks.

## Rules

| # | Mechanism | Vehicle (cost bps) | Rule | Control |
|---|---|---|---|---|
| T1 | Supply concession: dealers must be paid to absorb new coupon supply, so yields rise into auctions (Lou, Yan & Zhang 2013) | ZN (1.7) | Short ZN from the close before a cluster's first auction day to the close of its last auction day | The same short close-to-close on non-auction days |
| T2 | ... and recover after | ZN | Long ZN from the close of the cluster's last auction day to the next close | Long close-to-close on non-auction days |
| E1 | Crude inventory surprise is absorbed over the following hour | MCL (3.2) | EIA Wednesday: follow the 10:30-10:35 move from the 10:35 open to the 11:30 open | The same clock on non-release weekdays |
| E2 | ... or overshoots and reverts | MCL | Fade it, same window. E1 and E2 are both pre-registered because the head of desk asked "continuation vs reversal" | The same |
| N1 | The same storage-report mechanism in natural gas | NG (4.2; no micro in QC) | EIA Thursday: follow the 10:30-10:35 move to 11:30 | The same clock on non-release weekdays |
| G1 | Fix-related selling into the gold auction (documented price dips around London fixes) | MGC (0.9) | Short gold over the 30 minutes before 15:00 London | The same 30-minute window an hour earlier on the same days (every UK business day is a fix day, so there are no non-event days) |
| R1 | Commodity-index roll: index funds sell the front and buy the next CL contract on business days 5-9, so the front underperforms | CL front / second spread (2 x 1.8, charged once per roll) | Short front, long second, close to close on each roll day | The same spread on non-roll days |
| F1 | Month-end hedge-rebalancing flow at the London 4pm fix | M6E | **Dropped: 18 events < 30 (underpowered, not dead)** | |

## Notes

- **API print.** No point-in-time API print is available, so E1 and E2 are unconditional, as
  instructed.
- **Account size.** ZN and NG have no micro in this screen. A $2k account cannot carry ZN margin,
  so a ZN pass would need a vehicle check before paper trading.
- **R1 accounting.** R1 is scored one row per roll day so that t_day has the power, but the 2-leg
  cost is charged once per roll (3.6 bps / 5 per row), since the trade is held through the window.
