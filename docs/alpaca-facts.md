# Alpaca facts Atlas relies on

Each item: what we read, where, and on what date. Re-read when Alpaca changes
its docs or when a behaviour in paper contradicts an item here.

## Account structure — read 2026-09-08

- **Alpaca does not offer cash accounts.** "No, we do not offer cash accounts.
  All accounts are set up as margin accounts." Accounts under $2,000 equity are
  *limited margin*: "you can trade on unsettled funds and are not limited to
  waiting for trades to settle". — https://alpaca.markets/support/alpaca-cash-accounts
- **PDT applies to every Alpaca account**, including limited margin / 1×. Alpaca
  staff (Dan Whitnable): "All Alpaca accounts are currently margin accounts so
  all accounts are subject to the pattern day trading rules." —
  https://forum.alpaca.markets/t/pdt-with-limited-margin-account/14752
- `account.multiplier` is 1 (limited margin), 2 (Reg T, ≥ $2,000 equity) or 4.
  `account.non_marginable_buying_power` = "current available non-margin dollar
  buying power". — https://docs.alpaca.markets/reference/getaccount-1

**Consequence for Atlas — operator decision 2026-09-08.** The v2 brief's
cash-account / settlement-ledger design cannot be implemented at Alpaca, and
Alpaca is the *paper* broker only: the intended funded broker is Robinhood via
its MCP. Noah's decision: **no PDT guard and no settlement ledger in Atlas.**
The only entry rule is `cost <= non_marginable_buying_power` (1×). Which regime
applies for real money — Robinhood cash account (settled funds, good-faith
violations) or Robinhood Instant/margin (PDT under $25k) — is decided when that
adapter is built, and lives in it. `daytrade_count` is still recorded in every
snapshot as a fact. Atlas ignores margin and treats `non_marginable_buying_power`
as spendable regardless of the account's multiplier.

## Paper trading — read 2026-09-08

- Base URL `https://paper-api.alpaca.markets`. Options trading is enabled by
  default in paper. — https://docs.alpaca.markets/docs/paper-trading ,
  https://docs.alpaca.markets/docs/options-trading
- Paper balance: default $100k; "You can reset the paper trading account at any
  time later with arbitrary amount as you configure." Current UI flow: open a
  **new** paper account with the chosen amount and generate new API keys for it.
- Paper fills: only when marketable against NBBO; ~10% of orders are randomly
  partially filled; size is not checked against real liquidity.
- Options levels: 0 disabled · 1 covered calls / CSPs · 2 adds long calls and
  puts · 3 adds spreads. Atlas needs **level 2**. Fields:
  `options_approved_level`, `options_trading_level`, `options_buying_power`.

## Fees — schedule effective 2026-09-01, read 2026-09-08

Source: https://files.alpaca.markets/disclosures/BrokFeeSched.pdf and
https://alpaca.markets/support/what-are-the-commission-fees-per-option-contract

| fee | rate | applies to |
|---|---|---|
| stock commission | $0 | — |
| options commission | $0 ("Alpaca Trading API users will not encounter any commissions for options trading") | — |
| SEC fee | $0.0000206 × trade value | stock **sells** |
| FINRA TAF (stocks) | $0.000195 / share, max $9.79 / trade | stock **sells** |
| FINRA TAF (options) | $0.00329 / contract | option **sells** |
| OCC clearing | $0.025 / contract | option buys and sells |
| ORF | $0.015 / contract | option buys and sells |
| CAT | $0.000003 / executed equivalent share | buys and sells, stocks and options |

Paper accounts are not charged these. Atlas computes them on every fill anyway
(`atlas/fees.py`) so paper P&L is not flattered by a zero-cost assumption.

## Observed account properties — 2026-09-08

$2,000 paper account ("atlas" account created via Alpaca dashboard):
- `multiplier=4` (not 2 as expected for $2k equity; may be default paper setting)
- `options_trading_level=3` (spreads enabled; higher than the level 2 Atlas needs)

These values were read via `atlas status` on the fresh account with $2,000 starting
balance and zero positions.

## Multiplier threshold crossing — observed 2026-09-10

When equity fell from $2,000.00 to $1,974.33 (due to losing trades), the multiplier
collapsed from 4 to 1. This is a real small-account mechanic: limited margin (1×)
applies when equity < $2,000. Buying power is now strictly `non_marginable_buying_power`
with no margin available.

Timeline:
- 2026-09-08: equity=$2,000.00, multiplier=4
- 2026-09-10: equity=$1,974.33, multiplier=1

This threshold is relevant for account size management and should be surfaced on
the front page (not just in `atlas status`).

## Pre-open order handling — verified 2026-09-11

A market order with `time_in_force=day` submitted before market open participates
in the opening auction:

- Orders submitted before 9:28 AM ET receive opening auction fill (Nasdaq Official
  Opening Price for Nasdaq securities)
- Orders submitted between 9:28:01 and 9:29:59 miss NOOP protection and queue to
  9:30 open
- For Atlas: a `market/day` order submitted ≈9:25 AM ET fills at the opening
  auction price, matching v1's backtest assumption (next bar open + slippage)

Source: https://docs.alpaca.markets/us/docs/orders-at-alpaca
(section "Alpaca protects market and limit order orders...on the primary exchange
opening print", read 2026-09-11)

## V1 backtest slippage model — for comparison

V1's willr_oversold backtest modeled 0.1% slippage on every entry:
- Entry price: `entry_open * (1 + 0.01 / 100)` where entry_open is next bar's open
- Source: ~/stock_screener/backtester.py:64-67 (read 2026-09-11)

Atlas v2 uses market/day orders to the opening auction. Future work: compare actual
fill prices to opening bar to measure realized slippage vs v1's 0.1% assumption.

## Data API rate limits — read 2026-09-14, updated 2026-09-21

Source: https://docs.alpaca.markets/us/reference/stockbars (retrieved 2026-09-14, 2026-09-21)

- **Default (free/Basic plan)**: 200 requests per minute
- **Algo Trader Plus**: up to 10,000 requests per minute
- **HTTP 429 response**: Returned when rate limit exceeded
- **X-RateLimit-Reset header**: UNIX timestamp (seconds since epoch) when the rate limit window resets
  - Implementation: Wait until reset time if present, otherwise exponential backoff (2^retry_count seconds)
  - DD-2: Cap total wait at 60s per request, max 5 retries, then mark symbol as rate_limited

## Multi-symbol bars endpoint — read 2026-09-14, pagination verified 2026-09-21

`GET /v2/stocks/bars?symbols=AAPL,MSFT,GOOGL&timeframe=1Day&start=2026-01-01&end=2026-09-14`

Response format: `{"bars": {"AAPL": [...], "MSFT": [...], ...}, "next_page_token": "..."}`

Data point limit: 10,000 bars per response

**Batching strategy for Atlas (V2-011a)**:
- Universe: 501 symbols (panel_free_v1)
- Unbatched (single-symbol requests): 501 requests → ~3 minutes at 200 req/min (exceeds 180s timing budget)
- Batched (100 symbols/request): 6 requests → <2 seconds (within budget)
- Each symbol needs ~260 days of bars (1 year lookback) → 130K data points for 501 symbols (under 10K limit per batch with 100 symbols)

**Pagination behavior — verified 2026-09-21 (BB-1)**:
- Endpoint paginates at 10,000 bars per response
- With 100 symbols × 275 bars = 27,500 bars, each batch requires ~28 pages
- Response includes `next_page_token` when more data exists
- **Must follow pagination to exhaustion** - omitting `page_token` param on subsequent requests
  returns the first page again, silently dropping symbols that appear in later pages
- Observed: Without pagination, a 498-symbol scan returned 4 crossings (88% data loss);
  with pagination, same scan returned 88 crossings (complete data)
- Implementation: Loop while `next_page_token` exists, merge bars by symbol across all pages

## Stock snapshots endpoint — read 2026-09-16 (V2-018 Part 3)

Source: https://docs.alpaca.markets/reference/stocksnapshots-1 (retrieved 2026-09-16)

**Correct endpoint**: `GET https://data.alpaca.markets/v2/stocks/snapshots?symbols=AAPL,MSFT,...`

**Base URL**: `https://data.alpaca.markets` (NOT paper-api.alpaca.markets)

Market data endpoints (bars, quotes, trades, snapshots) use the data API base URL,
not the trading API base URL. Requests to `https://paper-api.alpaca.markets/v2/stocks/snapshots`
return HTTP 404.

Parameters:
- `symbols`: Comma-separated list of ticker symbols (e.g., "AAPL,MSFT,GOOGL")
- `feed`: Optional data source (sip, iex, delayed_sip, boats, overnight, otc)
- `currency`: Optional ISO 4217 currency code (defaults to USD)

Response format: `{"AAPL": {...}, "MSFT": {...}, ...}` where each value contains:
- `latestTrade`: Most recent trade with price (p), size (s), timestamp (t)
- `latestQuote`: Most recent bid/ask quote
- `minuteBar`: Most recent 1-minute bar
- `dailyBar`: Most recent daily bar (high, low, close, volume)
- `prevDailyBar`: Previous day's daily bar

Authentication: Requires APCA-API-KEY-ID and APCA-API-SECRET-KEY headers (same as trading API).

**Batching strategy for Atlas (V2-011a, V2-018)**:
- Universe: 501 symbols (panel_free_v1) filtered to ~498 tradable/fractionable
- Batch size: 100 symbols per request (Alpaca's documented limit)
- Expected batches: 5 requests (498 / 100 ≈ 5)
- Rate limit: 200 requests/minute (default plan) - 5 batches <<< 200 req/min

**Observed failure (2026-09-14 to 2026-09-16)**:
All 5 snapshot batches returned HTTP 404. Cause: universe.py/_filter_liquidity() was
calling `broker._request("GET", "/v2/stocks/snapshots", ...)` which used the broker's
`self.base` (`https://paper-api.alpaca.markets`). Fixed in V2-018 Part 3 by adding
separate `_data_request()` method using `DATA_BASE_URL`.

## Market calendar API — verified 2026-09-21

Source: https://docs.alpaca.markets/reference/calendar-1 (retrieved 2026-09-21)

**Endpoint**: `GET https://paper-api.alpaca.markets/v2/calendar`

**Parameters**:
- `start` (optional): First date to retrieve (inclusive, YYYY-MM-DD format)
- `end` (optional): Last date to retrieve (inclusive, YYYY-MM-DD format)

**Response format**: List of trading days only (weekends and holidays excluded)
```json
[
  {
    "date": "2024-09-16",
    "open": "09:30",
    "close": "16:00",
    "session_open": "0400",
    "session_close": "2000",
    "settlement_date": "2024-09-17"
  }
]
```

**Verified behavior** (2026-09-21):
- Request for 2024-09-20 to 2024-09-23 returns only: 2024-09-20 (Fri), 2024-09-23 (Mon)
- Saturday 2024-09-21 and Sunday 2024-09-22 are NOT in the response
- This is the authoritative source for "is today a trading day"

**T-1 defect found 2026-09-21**: cmd_scan and nightly used hours_until_open > 24
heuristic to detect weekends/holidays. This fails on Sunday after 09:30 ET when
next open is <24h away. Replaced with calendar lookup.

## Still to verify before Phase 3 (options)

- Contract multiplier field on `/v2/options/contracts` (expected 100).
- How the CAT "equivalent share" count is applied to options (expected ×100).
