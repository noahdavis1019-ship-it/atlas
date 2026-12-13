# Research desk — catalyst → price relationships

Separate from Atlas's single trading strategy. Atlas trades one strategy on paper; the
research desk **searches** for catalyst setups that might become one. It reads market data
only and never places an order.

**Goal.** Find repeatable cause → effect relationships between a catalyst (earnings,
guidance, analyst action, FDA, M&A, contract, offering, legal, or a news-less gap) and what
price does next, across the daily, 4h, 1h, 15m, 5m, 3m and 1m charts. Then turn the
relationships that survive into (a) a nightly watchlist and (b) strategies coded and
backtested in QuantConnect.

## Who does what

| Part | Tool | Where it runs |
|---|---|---|
| Data: daily, hourly, 1-minute bars + news since 2023 | Alpaca data API (same keys as Atlas) | GitHub Actions, nightly (`.github/workflows/research_desk.yml`) |
| Hypothesis tree: propose → test → branch or prune | Claude research loop ([LOOP.md](LOOP.md)) | Claude cloud scheduled task (computer can be off) |
| Chart confirmation, Pine indicators of findings | TradingView MCP ([TRADINGVIEW.md](TRADINGVIEW.md)) | Noah's computer, when it is on |
| Backtest of a finished strategy (fills, options) | QuantConnect | Only once a node is validated and coded |

## The honesty rules (enforced in code, see `tree.py`)

1. **Three windows.** Discovery 2024-01-01 → 2025-06-30 (the loop sees these rows).
   Validation 2025-07-01 → 2025-12-31 and holdout 2026 → now: **CI only, never committed**.
2. A **promising** node (n ≥ 30, t ≥ 2, beats its parent and the all-events control,
   positive in both halves of discovery) is tested on validation automatically.
3. A **validated** node gets **one** holdout test, ever. Fail = dead.
4. **No look-ahead.** Columns are prefixed by when they are known: `pre_` (before the
   open), `or15_` (09:45), `day_` (16:00). A node whose filter uses a column not yet known
   at its decision point is refused.
5. **Frozen specs.** Once evaluated, a node's filter/side/decision/hold cannot change.
   A new idea is a new child node.
6. The tree report prints how many nodes were tested and how many "promising" results
   are expected by chance alone.
7. Every return is net of 10 bps cost. Options are not modeled here (QuantConnect's job).

## Decision points and outcomes

| decision | known at | price measured from | holds |
|---|---|---|---|
| `open` | before 09:30 | first regular 1m open | 1030, eod, d1, d2, d5 |
| `or15` | 09:45 | close of the 09:44 bar | 1030, eod, d1, d2, d5 |
| `close` | 16:00 | session close | d1, d2, d5 |

`decision` and `hold` are research-desk terms (see docs/GLOSSARY.md); they are not Atlas's *entry* and *horizon*.

Sides: `long`, `short`, `with_gap`, `against_gap`.

## Feature table (one row per event)

- Event: `gap_pct`, `gap_dir`, `news_cat`, `news_n`, `intraday_news_n`
- Daily (prior close): ATR %, 5/20-day returns, above 20/50 EMA, EMA20 vs EMA50, EMA20 slope,
  distance from 52-week high, prior range, prior close position
- 4h / 1h (bars ended before 04:00 ET): EMA spreads, 10-bar return
- Prior-day volume profile: open vs POC (%), above VAH / below VAL, value-area width
- Premarket: volume vs prior day, premarket return
- First 15 min (1m / 3m / 5m): return, range, close position, vs VWAP, gap filled, relative
  volume, share of up bars, higher highs
- Session: open→close, close position, close vs VWAP, gap held, last-hour return, rel. volume
- Outcomes: `out_<decision>_<hold>`, plus intraday max favorable / adverse moves

**Not yet in the table: put/call ratio.** Needs per-underlying option volume history
(Alpaca option bars, or another source). Adding it is an open node for the loop; check
how far back Alpaca's option history goes before relying on it.

**Known bias:** the universe is today's S&P 500 (Atlas's panel), so names that left the
index since 2024 are missing. Results are an upper bound.

## Commands

```bash
python -m research_desk seed
python -m research_desk add --id R2.1 --parent R2 --filter "news_cat == 'earnings' and pre_above_ema50 == 1" --side with_gap --decision open --hold eod --rationale "..."
python -m research_desk evaluate --window discovery
python -m research_desk report
python -m research_desk build                 # needs Alpaca keys
python -m research_desk watchlist             # needs the CI cache
python -m pytest research_desk/tests -q       # its own tests; Atlas's `make test` is unchanged
```

## Files

- `tree/nodes.json` — every idea and its results (committed, the research record)
- `data/features_discovery.csv.gz` — discovery-window feature table (committed by CI)
- `reports/tree.md`, `reports/watchlist/<date>.md`, `reports/runs/<date>.log`

## Date-clustered t (2026-12-10)

Gaps bunch on market-wide days, so 20 trades on one session are closer to one piece
of evidence than to 20. `stats` reports `t_day`, the t with standard errors clustered by
session, and `days`, the number of distinct sessions. The gates (T_MIN, VAL_T_MIN) and
`split`'s ranking use `t_day` (`config.T_CLUSTER`). The report shows `t_day=…/<days>d`.

Rules changes re-grade (`config.RULES`): when the scoring rules change, discovery re-measures
nodes already past discovery; one that no longer passes goes back to pruned and its
validation / holdout move to `results.superseded`.

Ex-crash gate (2026-12-11): a discovery node must also pass MIN_N, T_MIN and a
positive mean with 2025-03-01..2025-04-30 removed (`config.CRASH`, `results.<w>.ex_crash`).

## Universe: liquid US stocks (2026-12-13)

Noah: "it doesn't just have to be SPY it can be any liquid stocks". `build.universe` takes
Alpaca's asset list (active and delisted, so the sample is not only today's survivors),
drops OTC venues, warrants/units and leveraged or inverse ETFs, and keeps names that
averaged config.LIQ_MIN_DOLLAR_VOL ($20M/day) in any month since WARMUP_START, plus
today's S&P 500. Cached ~monthly; any failure falls back to the S&P list
(`summary["universe_info"]["source"]`). Each event must also clear $20M/day over the 20
sessions before it and a $5 prior close (`summary["liquidity"]`). Hourly bars and news
stay S&P-only (entry features; news history is empty anyway).

## Bias stage: daily bars before entries (2026-12-13)

Noah: find a consistent bias first, then entries; swings may be option trades. Every gap
gets a daily-bar row (`bias.py`, `data/daily_discovery.csv.gz`) whether or not its minute
file exists, with outcomes from the gap day's open (`dopen`) or close (`dclose`) to the
close 1, 2, 5, 10 and 20 sessions later, SPY-adjusted with beta. Bias nodes live in
`tree/bias_nodes.json` and use `--stage bias` on seed / add / split / evaluate / report;
they face the same gates, validation and holdout as entry nodes. Overlapping holds share
their market path, so 5-day holds cluster by week and 10/20-day holds by month in t_day.
The plan, lane split and order of cuts are in `GAMEPLAN.md`.

## Bad opening prints are repaired

If the session's first print is more than 3% from the first minute's VWAP
(`config.OPEN_PRINT_TOL`), the VWAP is used as the open: for the gap, every `open` entry
and the open-based features. A gap that falls under 3% after the repair is dropped
(`skipped.gap_was_bad_print`). Found by the catalyst lane: TER 2025-01-30, VRSK 2025-02-26.

## Option flow (call vs put volume)

`options.py`: for each gap, contracts expiring within 30 days with strikes within 15% of
the prior close (Alpaca contract list, `status=inactive` for history), then their bars:
the prior session (`pre_opt_cp_prev`) and 09:30–09:44 of the gap day (`or15_opt_cp`,
`or15_opt_cp_with_gap` (> 0 = options lean the gap's way), `or15_opt_vol_rel`). 500 events
per run (`OPTION_FLOW_BUDGET`), cached in `$RD_HOME/options/`. Alpaca's option history starts
February 2024; earlier events get NaN.

## Spin-off gaps are dropped

Bars are split-adjusted only, so a parent's spin-off ex-date (GE 2024-04-02, FLEX
2024-01-03, J 2024-09-30) looks like a 15–25% gap down. The build reads Alpaca's
corporate actions and drops those events; the run summary counts them under `spin_offs`.

## Market adjustment (2026-12-10)

Every node is scored on its **excess return**: the trade's return minus beta × SPY's
return over the same entry→exit window (`market.py`). Beta is `pre_beta`, from the 120
sessions before the event, clipped to [0, 3]; 1 when unknown. This removes wins that only
came from the market moving the same way (e.g. a long set-up that "worked" in a rally).
`results` still keep the raw numbers as `node_raw`. Turn it off with
`config.MARKET_ADJUST = False`. Results measured before 2026-12-10 were raw: re-measure a
node before comparing it with a newer one.

## Gap study (2026-12-10)

Events are opens >= 3% away from the prior close (both directions); news-only days are off
(`config.NEWS_ONLY_EVENTS`). For each event the desk measures, per entry level, a pullback
trade: from 09:45 to 15:00 wait for price to return to the level on the far side of the gap,
fill there, exit at the close (`eod`) or at a stop 0.25 x daily ATR away (`eods`), or hold
1-5 days. Levels (`features.LEVELS`): VWAP, 5m EMA9, opening-range extreme, half-gap, prior
high/low, premarket high/low, prior POC, value-area edge, and two volume-delta levels (the
price where buying or selling was most one-sided before the gap, and in the first 15
minutes; delta is estimated from 1m bars as volume x sign(close - open)).

Call vs put volume: the nightly run probes whether this Alpaca account serves historical
option bars (`probe-options` in the run log). The feature is built only if it does.
Futures: no Alpaca data; not covered yet.
Catalysts: Alpaca serves no news before 2026-04 on this account (run 2: zero articles for
2023-01..2026-03), so `news_cat` is `none` for the study window. The catalyst agent tags each
gap from a Google search into `catalysts/web_tags.csv` (column `web_cat`, pre-open news only).
Alpaca news is still used for the nightly watchlist's after-close headlines.
