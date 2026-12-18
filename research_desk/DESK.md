# The desk: how the research lanes work together

Noah (2026-12-17): "you could even turn it into a trading desk type of setup for the workflow."

This is a research desk organized like a trading desk. **Nobody here places trades.** The research desk never trades. Atlas is paper-only, and nothing goes there without Noah's OK.

## Seats

| Seat | Session | Owns | Tree |
|---|---|---|---|
| Head of desk / risk | coordinator (session_01K2JwUHb3yQHCL1oMvDD1kD) | gates, the QC queue, data and build, daily desk note to Noah | all (read) |
| Intraday desk | scalp lane (session_01K2JwUGj8cS2wbLUhgskDwB) | scalps on liquid stocks and index/commodity futures proxies, 15 min to close | `scalp` |
| Swing / macro desk | swing lane (session_01K2JwUHw7TuFNrpTXjjH84b) | daily bias (d2–d20) on gap names and futures proxies; options as the vehicle for its passes | `bias` |
| Event desk | catalyst lane (session_01K2JwUG5RUQTsvLT67M3KHu) | gap catalysts (earnings vs other), then penny stocks ($1–$5) | `entry`, then `penny` |

## How an idea moves (the desk's order flow)

1. **Pitch.** A desk proposes splits, each with its economic reason in a comment. Up to 15 per cycle
   (Noah, 2026-12-18: full free rein, many genuinely different ideas; this was 3). Screening scripts may
   test more on discovery data, but every scan is counted in the tree's scan total. Validation and
   holdout still need review approval and are spent once, so a wider screen doesn't loosen the gates.
2. **Discovery.** The pitch must clear t_day ≥ 2 and N ≥ 30, judged per day, after that desk's costs.
3. **Risk review** (head of desk). Is there a real reason for it? Is it a duplicate of an existing node? Is it a crash-only result? Is it tradeable at the size and spread involved? A node that fails is parked with the reason written down.
4. **Validation, once. Holdout, once.** No re-cuts after either one.
5. **QC backtest.** Only holdout_pass nodes with holdout t_day ≥ 1 qualify, run on the real vehicle: the futures contract, an option spread, or a pair. QC shows Sharpe, drawdown, fees and turnover.
6. **Paper.** Only on Noah's say-so, through Atlas.

## Rhythm

- **Nightly build** (CI): data, tables, seed and evaluate for every stage, reports.
- **Morning desk note** (14:17 UTC, head of desk): build health, then each desk's book, which is its open nodes, what's in validation or holdout, and the QC queue. Anything that passed goes at the top for Noah.
- **Desks** work their own tree between notes and report passes to the head of desk. No desk edits another desk's tree.
