# Event desk: scheduled corporate events. Power check and pre-registration (2026-12-20)

Coordinator's direction (2026-12-20, from Noah): scheduled events with dates known in advance, on
liquid names with options. Grep first, check power before returns (n ≥ 80 or don't run), at most 6
rules. **No return has been computed for any event below.**

## Power check (counts only)

"Liquid" means price ≥ $10, 20-day ADV ≥ $20M, and options listed, all at decision time. The
window is discovery, 2024-01-02..2025-06-30.

| Idea | Source (free, point-in-time) | Qualifying events | Decision |
|---|---|---|---|
| **E1 IPO lockup** | EDGAR form.idx 424B4 (first per filer, 2023-07..2024-12) → today's ticker. IPO = no bars 5–40 days before. Lockup = +180 days. Checked 10 sessions before. | 236 IPOs with a lockup in discovery; 204 had data; **22** liquid with options (run 50593758807) | **underpowered, not run.** Survivor bias (delisted IPOs unmapped) can only make it smaller. |
| **E2 S&P 500 add / delete** | Wikipedia "Historical components of the S&P 500" (effective dates; S&P release links give announcement dates) | **~24** changes in discovery | **underpowered, not run.** Pooling S&P 400/600 changes would need S&P's releases, but spglobal.com and press.spglobal.com return 403 to automated fetches. |
| **E3 quad-witching week** | calendar | **6** weeks | dropped (n by construction) |
| **E4 PDUFA (own)** | EDGAR full-text search "PDUFA" in 8-Ks (598 docs), target dates parsed | 117 (ticker, date) in discovery; **51** liquid with options on 29 names (run 50594516498). This is an overcount, since one sentence can yield several dates. | **underpowered, not run** |
| Product / investor events (own; Apple September, NVDA GTC) | company calendars | a handful per year by construction | not counted, underpowered |
| **E5 ex-dividend (own)** | QC dividend events (ex-date, amount) on the desk's 499-name universe | **2,343** (run 50593758807) | **powered: pre-registered below** |

## E5 ex-dividend: pre-registration (written before any return was read)

**Mechanism.** Ex-dates of regular dividends are known weeks ahead from the declaration.
- Dividend-capture demand should lift prices into the ex-date.
- Tax clienteles should make the ex-day price drop smaller than the dividend (the "ex-day premium").
- Capture sellers should depress the price just after.

**Events.**
- Regular dividends only: the amount is within ±20% of the name's previous dividend, and the
  previous ex-date was 60–120 days earlier. Such a dividend is predictable from the name's own
  history at the decision time, so a late-declared special dividend cannot leak in.
- Names: liquid with options at the decision session.
- Prices: QC raw (unadjusted) closes. The dividend amount is QC's.

**Rules.** Each rule is a long trade, close to close, with returns net of the desk's 10 bps
round-trip cost.

| id | Entry → exit | Return | Condition |
|---|---|---|---|
| X1 | close(ex − 5) → close(ex − 1) | price return | all events |
| X2 | close(ex − 1) → close(ex) | (P_ex + D) / P_cum − 1 (the long collects the dividend) | all events |
| X3 | close(ex) → close(ex + 5) | price return | all events |
| X4 | as X1 | | high-yield payments: D / P_cum ≥ the 2023 median of qualifying events |
| X5 | as X2 | | high-yield, same cut |

**Control (desk standard).** The same names on random sessions at least 10 sessions from any
ex-date, with the same hold and the same cost, sampled at 1:1.

**Bar (discovery).**
- n ≥ 80
- mean net > 0
- t_day (clustered by date) ≥ 2.5. Five rules are tested, so the bar is set above 2.
- both halves > 0, and ex-crash (2025-03..04) > 0
- beats the matched control by Welch t ≥ 2

2023 is a labelled pre-check, and is where the X4/X5 yield median is fixed.

**Prior.**
- X2's ex-day premium is a few basis points in large caps, so it is likely below the 10 bps cost.
- X1's run-up is documented but small.
- X3 is the least supported.
- I expect at most one of X1 or X4 to show anything, and it probably won't clear the cost.

**Code.** `qc/ev_exdiv.py`, after approval. It measures on QC with raw prices and dividend amounts.
All numbers go to runtime statistics. Validation and holdout are not read.
