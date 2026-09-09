# Atlas v2

A small-account swing trading system for a $2,000 Alpaca **paper** account.
US equities (fractional) and long single-leg options, nightly, unattended.

Read in this order: `docs/GLOSSARY.md` → `docs/alpaca-facts.md` → this file.
The build brief and the v1 retrospective live in the Atlas project on claude.ai.

## Front page

```
$ atlas front
============================================================
  Completed forward trades: 0
============================================================
```

If that number is not growing, nothing else here matters.

## Status — Phase 0

| phase | state |
|---|---|
| 0 Connection and truth | **DONE** — smoke test passed 2026-09-09, drift=0 after wipe+resync |
| 1 One strategy, stocks, end to end | **DONE** — willr_oversold live, AMZN filled 2026-09-09, 1 completed trade |
| 2 Nightly loop + picker | **DONE** — launchd automation working, market calendar aware, picker ranks signals, 39 tests passing |
| 3 Options executor | **DONE** — long call entry working, AAPL260909C00315000 filled 2026-09-09, selection + pricing functional; cash reconciliation needs option fill accounting (known issue) |
| 4 Weekly horizon | **DONE** — rsi2_weekly strategy added, multi-horizon scanning live, picker ranks daily+weekly signals together, 39 tests passing |
| 5 Measurement + tripwires | not started — deliberately |

## Setup (on the Mac)

```bash
cd ~/Projects/atlas
python3 -m venv .venv && source .venv/bin/activate
make install                     # pip install -e ".[dev]"
make test                        # 21 tests, all against the fake broker

# paper keys — the file must be chmod 600; values are never printed
mkdir -p ~/atlas-keys
cat > ~/atlas-keys/alpaca-paper.env <<'EOF'
ALPACA_API_KEY_ID=...
ALPACA_API_SECRET_KEY=...
EOF
chmod 600 ~/atlas-keys/alpaca-paper.env
```

Open a **new** paper account in the Alpaca dashboard with a **$2,000** balance
and use *its* keys (docs/alpaca-facts.md, "Paper trading").

## Phase 0 done-criterion

Run during market hours (9:30–16:00 ET):

```bash
atlas status                     # reads the account; must show cash≈2000, daytrade_count=0
atlas smoke SPY 10               # snapshot → buy $10 SPY → fill → reconcile → snapshot
```

Phase 0 is done when `atlas smoke` prints:

```
[reconcile] attempted=3 succeeded=3 skipped=0
  ...
  cash_derived: <cash before − fill value>
  drift: 0
PHASE 0 PASS: order placed, fill read back, zero drift
```

Then, any time the market is open:

```bash
atlas close SPY                  # exit → fill → reconcile; front page then shows 1 completed trade
atlas front
```

Wipe test, any time: `rm ~/.atlas/atlas.sqlite && atlas resync` must end in `drift: 0`.

## Phase 2 done-criterion

Automation and picker improvements:

```bash
atlas schedule install       # install launchd job for daily 6 PM runs
atlas schedule status        # verify installed=True, loaded=True
atlas nightly                # manual run shows picker ranking in reasons
```

Phase 2 is done when:
- `atlas schedule install` creates `~/Library/LaunchAgents/com.atlas.nightly.plist`
- Plist runs `atlas nightly` daily at 6 PM (18:00)
- Market calendar check: skips weekends/holidays (next_open > 24h away)
- Picker ranks signals by Williams %R (most oversold first)
- Logs to `$ATLAS_HOME/logs/nightly.{log,err}`

Test automation:
```bash
atlas schedule install && sleep 1 && launchctl list | grep com.atlas.nightly
atlas schedule uninstall
```

## Phase 3 done-criterion

Options executor (long calls):

```bash
atlas option AAPL 200           # enter long call for AAPL with $200 budget
# Shows: contract selection, premium, order filled
# Known issue: cash drift after option fill (reconcile needs option accounting)
```

Phase 3 is done when:
- `atlas option SYMBOL BUDGET` selects a call contract (ATM-10%OTM, with quote)
- Premium calculated from option chain mid price
- Order submitted and filled
- Contract symbol format: `SYMBOL + YYMMDD + C + strike×1000` (e.g. `AAPL260909C00315000`)
- Affordability check: `premium × contracts × 100 <= budget`

Note: Paper account "indicative" feed only provides quotes for near-term expirations.
Production (with real-time feed) would target 30-60 day expirations.

Known issue: Cash reconciliation shows drift after option fills. Option fills need
special handling in derived cash calculation (options cost premium×100, not price×qty).

## Phase 4 done-criterion

Multi-horizon scanning (daily + weekly):

```bash
atlas nightly                # scans both willr_oversold (daily) and rsi2_weekly
# Shows: signals from both horizons ranked together by strength
```

Phase 4 is done when:
- `atlas/picker/rsi2_weekly.py` implements RSI(2) < 10 on weekly bars
- Weekly bars resampled from daily bars (rule: never fetch weekly)
- Nightly scanner runs both `willr.scan_universe()` and `rsi2_weekly.scan_universe()`
- Picker ranks signals from both horizons together (lower value = stronger/more oversold)
- Signal dicts include `"horizon"` field: `"daily"` or `"weekly"`
- Reason strings show strategy type: `willr=` for daily, `rsi=` for weekly
- All tests passing (39 tests)

Test multi-horizon scanning:
```python
# In a test file or manual check:
daily_signals = willr.scan_universe(syms, bars_by_symbol)
weekly_signals = rsi2_weekly.scan_universe(syms, bars_by_symbol)
all_signals = daily_signals + weekly_signals
# Should find signals from both strategies and rank them together
```

## Layout

```
atlas/config.py          paths, credentials, the paper URL (the only URL), rule-4 guard
atlas/fees.py            dated fee schedule; used on every fill
atlas/execute/           types · broker (AlpacaPaper + FakeBroker) · guard (spendable) · stocks (enter/exit)
atlas/record/            store (SQLite, facts only) · reconcile (pull_facts / snapshot / reconcile / resync)
atlas/measure/           pnl — trades and summary computed from fills, never stored
atlas/cli.py             status · sync · reconcile · resync · smoke · close · front
atlas/{data,picker,sizing,app}/   empty until their phase
tests/                   fake broker only; a test that reaches ~/.atlas fails on purpose
```

## Rules (from the brief; each is a v1 scar)

1. Alpaca is the source of truth; the store is derived and rebuildable (`atlas resync`).
2. Store facts, compute metrics — `tests/test_phase0_roundtrip.py::test_store_has_no_metric_columns`.
3. Glossary before schema — `docs/GLOSSARY.md`; banned words are a test.
4. No test touches a production path — `atlas/config.py::atlas_home`, `tests/conftest.py`.
5. Every threshold carries its reasoning — see `guard.check_entry`, `reconcile.QTY_TOL/CASH_TOL`.
6. Zeros have denominators — every run records attempted / succeeded / skipped with reasons.
7. Failure domains isolated — (Phase 2).
