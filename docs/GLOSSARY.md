# Atlas v2 — Glossary

One name per concept. One concept per name. A name that means two things is a
defect, not a style issue. This file was written before the schema (rule 3) and
every table, column, log field and CLI flag must use these names exactly.

## Environment

| term | meaning |
|---|---|
| **paper** | The Alpaca paper endpoint `https://paper-api.alpaca.markets`. The only endpoint Atlas knows. |
| **test** | Code under `tests/`. Runs against the **fake broker** and a database under a temporary directory. Can never reach paper (rule 4). |
| **atlas home** | `ATLAS_HOME` — the directory holding the derived database and logs. Default `~/.atlas`. Tests override it to a temp dir; the store refuses to open a non-temp path while under pytest. |

There is no "live". The word does not appear in code, config, records or logs; the concept is **funded**, above.

## Account

| term | meaning |
|---|---|
| **account** | The single Alpaca paper account Atlas trades. Alpaca's `/v2/account`. |
| **equity** | Alpaca `account.equity`: cash + market value of positions. |
| **cash** | Alpaca `account.cash`: cash balance, settled or not. |
| **spendable** | Alpaca `account.non_marginable_buying_power`. The dollars Atlas may commit to new entries. At 1× limited margin this is the honest "how much can I buy" number. |
| **daytrade_count** | Alpaca's `account.daytrade_count`. Recorded in snapshots as a fact. Atlas enforces no rule on it (operator decision, `docs/alpaca-facts.md`). |
| **funded** | A real-money broker account. Atlas has none; the intended funded broker is Robinhood via its MCP, not Alpaca. Broker-specific trading rules (settlement or PDT) belong to that broker's adapter when it exists. |

## Instruments and time

| term | meaning |
|---|---|
| **symbol** | An Alpaca-tradable ticker (`AAPL`) or option contract symbol (`AAPL260117C00150000`). |
| **bar** | One daily OHLCV row. Atlas has only daily bars. Weekly bars are **resampled** from daily bars, never fetched. |
| **session** | One US equity trading day. Holding periods are counted in sessions. |
| **signal_bar_date** | The date (YYYY-MM-DD) of the completed bar the signal was computed from. For a Sunday scan, this is Friday's bar date. Used for forward return calculation (not the scan session date). |
| **horizon** | Which entry rules a signal came from: `daily` (hold ~3–10 sessions) or `weekly` (hold ~2–6 weeks). Not a bar spacing. Not a holding period. |
| **hold** | How many sessions a position has been open. |

`interval` is banned (v1 used it for both bar spacing and holding period).

## Deciding

| term | meaning |
|---|---|
| **strategy** | A fixed, named entry rule with stated thresholds: `willr_oversold` (Williams %R < -95, hold 5 sessions). |
| **strategy_version** | The versioned strategy identifier (e.g., `willr_oversold@1`). Bumped on ANY change to entry, exit, filter, or ranking logic. Written to every candidate file and run record for forward reproducibility. |
| **signal** | A (strategy, symbol, session) triple where the rule fired. Nothing has been sized or submitted. |
| **candidate** | A signal the **picker** ranked and kept, with a stated `reason`. |
| **picker** | The nightly ranker over signals. Ranks by strength (most oversold = lowest value first). Emits one candidate per run. |
| **universe** | The list of symbols the nightly scanner evaluates. Phase 1: a small fixed list; later phases: SP500 or broader. |
| **refusal** | A candidate the executor declined, with `reason` and the number that caused it (e.g. `spendable=41.20 < cost=55.00`). |

## Data

| term | meaning |
|---|---|
| **bar cache** | Daily OHLCV data cached at `$ATLAS_HOME/bars/`, fetched from Alpaca data API (`data.alpaca.markets`, IEX feed). The cache is derived; bars are facts; `atlas.data.bars.clear_cache()` rebuilds from Alpaca on demand. Cache freshness: if latest bar is from today or yesterday, use cache; else refetch. |

## Acting

| term | meaning |
|---|---|
| **order** | An Alpaca order. Identified by Alpaca's `order_id`. Atlas stores `client_order_id` too, prefixed `atlas-`. |
| **fill** | One execution of an order: `price`, `qty`, `filled_at`, `order_id`, `activity_id`. From Alpaca's `/v2/account/activities/FILL`. **The atomic fact.** |
| **submitted_pending** | Order was accepted by the broker but not filled yet (status=new). A market order submitted pre-open sits pending until the 09:30 auction. Not a failure — the designed timing per `docs/alpaca-facts.md`. |
| **already_entered_this_session** | Nightly refused duplicate entry: an Atlas buy order for this symbol already exists this session (since previous close). Read from broker orders API, not local store (rule 1). GitHub scheduler can fire late or workflows can be manually re-run; reading broker state makes nightly idempotent even on a fresh runner. |
| **exit_already_submitted** | Nightly refused duplicate exit: an Atlas sell order for this symbol already exists this session. Read from broker orders API, not local derived position. Exit logic is idempotent: second exit attempt detects pending sell and refuses. |
| **position** | Alpaca's current holding in a symbol. Atlas's *derived position* is Σ signed fill qty per symbol and must equal Alpaca's. Symbols can be stocks (e.g. `AAPL`) or option contracts (e.g. `AAPL260117C00150000`). |
| **trade** | A completed round trip in one symbol: entry fills followed by exit fills that bring derived qty to zero. **The front-page number counts trades.** Applies to both stocks and options. |
| **entry / exit** | The buy that opens / the sell that closes (long-only, so never ambiguous). |
| **option contract** | A standardized option security from `/v2/options/contracts`. Symbol format: underlying + expiration (YYMMDD) + type (C/P) + strike×1000 (e.g. `AAPL260117C00150000` = AAPL call expiring 2026-01-17, strike $150.00). Multiplier: 100 shares per contract. |
| **premium** | The price per share of an option contract. Total cost = premium × contracts × multiplier. Quoted as mid = (bid + ask) / 2 from the option chain snapshot. |
| **strike** | The agreed price at which an option can be exercised. Atlas selects ATM to 5% OTM strikes (strike ∈ [stock_price, stock_price × 1.05]). |
| **expiration** | The date an option expires. Atlas targets 30-60 day window (sweet spot for theta vs. time value). |
| **asset_class** | Derived from symbol format: symbols containing digits are options (e.g. `AAPL260117C00150000`), symbols without digits are stocks (e.g. `AAPL`). Used for P&L calculation and fee selection. |
| **contract_value** | The dollar value of a fill: for options, `price × qty × 100`; for stocks, `price × qty`. The ×100 multiplier applies to options because each contract represents 100 shares. |

## Recording

| term | meaning |
|---|---|
| **store** | The SQLite database at `$ATLAS_HOME/atlas.sqlite`. Holds facts only. |
| **fact** | Something Alpaca said: an order, a fill, an account snapshot, a position snapshot. Persisted verbatim with its raw JSON. |
| **metric** | Anything computed from facts: P&L, return, win rate, hold. **Never persisted** (rule 2). |
| **snapshot** | The account and positions as Alpaca reported them at one instant. |
| **run** | One invocation of a loop (`smoke`, `reconcile`, `resync`, `nightly`, `scan`). Every run records `attempted / succeeded / skipped` with reasons (rule 6). Timestamps stored UTC, displayed ET. |
| **scan** | The scanner-only mode that evaluates universe and records candidates but never submits orders. Seven-day scanning: runs on all days including weekends/holidays. Exit 0 even when market is closed. |
| **nightly** | The automated scanner that runs daily pre-market: universe → bars → willr scan → picker (ranks signals) → sizer → enter → reconcile. Runs at 9:25 AM ET to fill at opening auction (matches v1 backtest timing: next bar open). Market calendar aware: skips weekends/holidays. |
| **schedule** | launchd automation for nightly runs. `atlas schedule install` writes `~/Library/LaunchAgents/com.atlas.nightly.plist` to run `atlas nightly` daily at 9:25 AM ET (pre-open). Logs to `$ATLAS_HOME/logs/nightly.{log,err}`. Timing rationale: v1 backtest assumes next bar open entry; market/day orders before 9:28 AM fill at opening auction (docs/alpaca-facts.md). |
| **market calendar** | Trading day awareness via `broker.clock()`. Nightly proceeds if market is open or was open today (after-hours); skips if next_open > 24h (weekend/holiday). ~252 trading days/year, ~113 non-trading days. |
| **reconcile** | Compare derived state to Alpaca and report **drift**. |
| **drift** | Any difference between derived state and Alpaca: a symbol whose qty differs, an order Alpaca has that the store lacks, a cash difference beyond one cent. Zero drift is the only passing result. |
| **resync** | Rebuild the store from Alpaca's orders and fill activities. The store is derived; resync is how a wipe becomes a non-event (rule 1). |

## universe_empty

**What happened:** No symbols passed filters — all failed snapshot fetch or all fell below price/volume floors.

**What did NOT happen:** Symbols crossed the signal threshold but were refused for capacity or risk reasons. A zero with no denominator is indistinguishable from "nothing crossed threshold" (rule 6).

**Not to be confused with:** `asset_filter_failed` (tradable/fractionable check failed before snapshots), `market_closed` (no symbols evaluated due to calendar), or `evaluated: 0` without a flag (which is the defect this prevents).

**Counter:** Sets `report["universe_empty"] = 1` in run.detail.

**Exit code:** 1 (nonzero). Atlas front displays: `UNIVERSE_EMPTY <timestamp> (<reason>)`.

## asset_filter_failed

**What happened:** Tradable/fractionable filter raised AssetFilterError (HTTP 500, network failure, Alpaca /v2/assets unreachable).

**What did NOT happen:** Snapshots fetched but returned zero passing symbols. This failure occurs before snapshot batches are even attempted.

**Not to be confused with:** `universe_empty` (snapshots succeeded, all symbols rejected by floors), `broker_unreachable` (broker failure during order submission), or a transient HTTP error that should retry.

**Counter:** Sets `report["asset_filter_failed"] = <error message>` in run.detail. Appends to `reasons`.

**Exit code:** 1 (nonzero). Atlas front displays: `ASSET_FILTER_FAILED <timestamp> (<reason>)`.

## broker_unreachable

**What happened:** BrokerError raised during nightly execution (network/DNS/connection failure to paper-api.alpaca.markets). The broker infrastructure failed.

**What did NOT happen:** Atlas code crashed with a logic error. The failure is transient infrastructure, not a code defect.

**Not to be confused with:** `crashed` (unexpected exception, bug in Atlas code), `asset_filter_failed` (data API failure, not broker API), or a refused order (which records `exit_refused` or `refused`).

**Counter:** Appends `broker_unreachable: <exception>` to `reasons` in run.detail.

**Exit code:** 1 (nonzero). Atlas front shows the run with `drift` or normal display, depending on whether reconcile ran.

## crashed

**What happened:** Unexpected exception raised (logic error, bug, unhandled edge case in Atlas code).

**What did NOT happen:** Broker infrastructure failure, or a cross-strategy guard (NotImplementedError, which re-raises).

**Not to be confused with:** `broker_unreachable` (infrastructure failure), `asset_filter_failed` (data API failure), or NotImplementedError (cross-strategy guard that must re-raise, not catch).

**Counter:** Appends `crashed: <ExceptionType>: <message>` to `reasons` in run.detail.

**Exit code:** 1 (nonzero). Atlas front displays: `CRASHED <timestamp>` (if run did not finish), or normal display with reasons visible in detail.

## market_closed

**What happened:** Seven-day scanning logic ran on a non-trading day (weekend or holiday). Universe was evaluated and candidates recorded, but no orders submitted because the market will not open within 24 hours.

**What did NOT happen:** A trading-day run that refused to submit for other reasons (position limit, spendable < min, etc.). This is specifically the calendar guard that distinguishes trading days from non-trading days.

**Not to be confused with:** `broker_unreachable` (network/infrastructure failure), `universe_empty` (no symbols passed filters), or a refusal on a trading day where the market is open but other conditions block submission.

**Counter:** Sets `submitted: 0` with `reason: market_closed` in run.detail.

**Exit code:** 0 (success). Scanner runs are successful even when they don't execute. The scan happened, candidates were recorded, and execution was correctly skipped.

## universe_incomplete

**What happened:** Too many symbols (> 5, about 1% of 497) failed bar fetch due to rate limits or errors. With ~88 crossings/day on average, a 1% gap removes ~1 expected crossing. More than that can change which symbol ranks first, invalidating the ranking. Exits still ran (rule 7: one failing symbol does not stop others), but entries were refused.

**What did NOT happen:** Complete universe failure (universe_empty), or acceptable noise (≤ 5 fetch_failed). This is the partial-data guard: enough data is missing that ranking is unreliable.

**Not to be confused with:** `universe_empty` (0 symbols passed filters), `rate_limited` (individual symbol exhausted HTTP 429 retries), or normal fetch_failed count ≤ 5 (acceptable noise).

**Counter:** Sets `report["universe_incomplete"] = <count>` in run.detail when fetch_failed > 5.

**Exit code:** 1 (nonzero). Atlas front displays: `UNIVERSE_INCOMPLETE <timestamp> (<n> fetch_failed)`.

## insufficient_history

**What happened:** Symbol has complete, up-to-date bar data but fewer bars than the strategy requires. The data returned is correct; the symbol's listing history is simply too short to compute the signal.

**What did NOT happen:** A data outage, fetch failure, or missing sessions. The fetch succeeded and returned all available data. This is a characteristic of the symbol (recently listed), not a failure of the data source.

**Not to be confused with:** `fetch_failed` (empty frame, stale last date, or missing sessions in the middle of the range). A symbol with insufficient_history has complete data for its entire lifetime; it just hasn't been trading long enough for the strategy's lookback window.

**Counter:** Counted separately from `fetch_failed` in bar fetching logs. Symbols with insufficient_history are excluded from scan evaluation (cannot compute signal).

**Example:** Symbol Q (Qnity Electronics) listed 2025-11-03, returned 221 complete bars. This is insufficient_history (< 19 bars needed for willr), not fetch_failed. Q's data is complete; Q's history is short.

**Minimum bars:** willr_oversold requires WILLR_PERIOD(14) + 5 = 19 bars minimum.

## rate_limited

**What happened:** Symbol's bar data fetch exhausted HTTP 429 retry attempts. Alpaca data API returned 429 (rate limit exceeded) repeatedly, and after waiting for X-RateLimit-Reset or exponential backoff, max retries (5) or max wait (60s/request) was reached.

**What did NOT happen:** A successful fetch, or a fetch that failed for other reasons (HTTP 404, empty response, stale data). This is specifically the "we tried but the API kept saying 'slow down' and we ran out of patience" case.

**Not to be confused with:** `fetch_failed` (other data fetch errors), `insufficient_history` (complete data but too few bars), or `universe_incomplete` (aggregate condition when > 5 symbols fail).

**Counter:** Tracked separately from other fetch failures. Symbols marked rate_limited are reported as such in bar fetch logs and count toward fetch_failed totals that trigger universe_incomplete.

**Mechanism:** DD-2 implementation in atlas/data/bars.py: wait for X-RateLimit-Reset header (UNIX timestamp) if present, else exponential backoff 2^retry_count seconds. Cap at 60s/request, max 5 retries. Raise RuntimeError("rate_limited:...") when exhausted.

## UI

| term | meaning |
|---|---|
| **funnel** | The UI visualization of a nightly run's progression through stages: evaluated → crossed → passed_filters → sized → submitted → filled, with refused shown as a red bar and refusal reasons listed beneath. |
| **stage** | One step in the nightly funnel: `evaluated` (all symbols scored), `crossed` (triggered the entry rule), `passed_filters` (ranked and kept by the picker), `sized` (affordable), `submitted` (order sent), `filled` (execution confirmed). Stage counts are read from `runs.detail` JSON. |
| **dot** | One day's indicator in the 30-day calendar strip on the funnel tab. Green: nightly ran and filled > 0. Grey: ran with 0 filled. Red: `error:` string in `detail.reasons`. Empty: no nightly run that day. Clicking a dot loads that day's funnel. |

## Money

| term | meaning |
|---|---|
| **fee** | Regulatory cost of a fill, computed from `atlas/fees.py` using the dated schedule there. Paper Alpaca charges nothing; Atlas charges itself anyway. |
| **realized P&L** | Σ(exit proceeds) − Σ(entry cost) − Σ(fees) over a trade's fills. Computed on read. |
| **unrealized P&L** | Alpaca's `position.unrealized_pl`. Read from Alpaca, never stored as ours. |

## Characteristics

V-1: Pure functions of bar data describing what a setup looks like (base tightness, volatility regime, volume, distance from highs, trend). Computed as of signal_bar_date. If a feature can't be computed (too few bars), it is omitted from the candidate record.

| term | meaning |
|---|---|
| **atr20_pct** | ATR(20) as ratio to close (e.g., 0.0267). Measures absolute volatility normalized by price. Y-4: Changed from percentage to ratio for consistency. |
| **atr20_pctile_252** | ATR(20) percentile within its own trailing 252 bars. Is current volatility high or low relative to the past year? |
| **bb_width_pctile_126** | Bollinger(20,2) bandwidth percentile over trailing 126 bars. Is the base tight or wide relative to recent history? |
| **range20_atr** | (max High - min Low over prior 20 bars) / ATR(20). How much price range the base covers, normalized by volatility. |
| **bars_since_52w_high** | Bars since the last close at a 52-week high. How long since this symbol was at peak strength. |
| **dist_52w_high_pct** | (close / 52-week high close) - 1, as percentage. How far below the 52-week high. |
| **above_ema200** | Is close above EMA(200)? Long-term trend direction. |
| **vol_ratio_20** | volume / mean volume over prior 20 bars. Is today's volume elevated or subdued? |
| **dollar_vol_20** | Mean(close × volume) over prior 20 bars. Dollar liquidity. |

## Missing values

A missing value is `NULL` in the store and `None` in Python. The strings
`"unknown"`, `"n/a"`, `"none"` and `""` are never written to a field that has a
meaning. If a value can't be known, the row records *why* in a `reason` column.

## Banned words

`book` · `interval` · `mode` · `live` · `unknown` · `ledger` · `journal` · `attestation` · `quarantine` · `reconstruct`

## Research desk (`research_desk/` only)

The research desk searches for catalyst setups; it never trades. Its terms apply only
inside `research_desk/`. Where a word differs from Atlas's own, Atlas's meaning wins everywhere else.

| term | meaning |
|---|---|
| **catalyst event** | A (symbol, session) where the open is ≥ 2% from the prior close, or a categorized headline appeared between the prior close and the open. |
| **node** | One testable idea in the hypothesis tree: filter, side, decision, hold, parent, rationale. Frozen once evaluated. |
| **decision** | When a node's conditions are known and its outcome is measured from: `open`, `or15` (09:45), `close`. Not Atlas's *entry*. |
| **hold** | How long a node's outcome is measured: `1030`, `eod`, `d1`, `d2`, `d5`. Not Atlas's *horizon*. |
| **window** | Date span a node is measured on: `discovery` (visible to the research loop), `validation` and `holdout` (CI only; holdout once per node). |
| **promising / validated / holdout_pass** | Node statuses after discovery, validation and holdout. Only `holdout_pass` may become a QuantConnect strategy draft. |
- **spin-off gap (research desk)** — the parent stock opening lower on a spin-off ex-date by roughly the value of the spun-off company. Split-adjusted bars show it as a gap, but it is not a catalyst move, so the build drops these events (`summary["spin_offs"]`).
- **bad opening print (research desk)** — a first trade of the session more than 3% from the first minute's VWAP. The build uses the VWAP as the open instead; a gap that exists only because of the print is dropped.
- **option flow (research desk)** — call vs put volume on a gap stock: the whole session before the gap (`pre_opt_cp_prev`) and the first 15 minutes of the gap session (`or15_opt_cp`, `or15_opt_cp_with_gap`, `or15_opt_vol_rel`), over contracts expiring within 30 days with strikes within 15% of the prior close. Logged as log((calls+1)/(puts+1)); NaN before February 2024 or with no listed contracts.
- **pullback (research desk)** — a `pb_<level>` decision: after 09:45, the first return of price to a level on the far side of the gap (support under a gap up, resistance over a gap down), filled at that level. No trade if the level was already on the wrong side of price at 09:45.
- **level (research desk)** — one of `features.LEVELS`: VWAP, 5m EMA9, opening-range extreme, half-gap, prior high/low, premarket high/low, prior POC, value-area edge, volume-delta levels.
- **volume delta (research desk)** — buy-minus-sell volume estimated from 1m bars as volume × sign(close − open); a delta level is the price bin where it was most one-sided.
- **eods (research desk)** — hold to the close with a stop 0.25 × daily ATR beyond the fill.
- **bias stage (research desk)** — Stage 1 of `research_desk/GAMEPLAN.md`: which way a gap drifts over the next session to month, from daily bars only, before any minute-level entry is studied. Its own tree (`tree/bias_nodes.json`) and table (`data/daily_discovery.csv.gz`); same gates as the entry tree.
- **dopen / dclose (research desk)** — bias-stage decisions: enter at the gap day's open (only `pre_*` known) or at its close (`d0_*` also known). Holds `eod` (dopen only), `d1`, `d2`, `d5`, `d10`, `d20` = close k sessions after the gap day.
- **d0_ features (research desk)** — facts of the gap day known only at its close: close location in the range, whether the gap held, open-to-close move with the gap, volume vs the 20-day average.
- **liquid universe (research desk)** — the symbols the desk studies: today's S&P 500 plus every US-listed stock or ETF (active or delisted, not OTC, not leveraged/inverse) that averaged $20M a day in any month since 2023. An event also needs $20M a day over the 20 sessions before it and a prior close of at least $5.
