# CLAUDE.md — how to work in this repository

You are the implementer. The PM is a separate Claude chat (the "Atlas" project on
claude.ai); Noah relays its queue here and your reports back. Work one queue item
at a time, report with numbers you read this run, commit at the end of every item.

## Read first, in this order
1. `docs/GLOSSARY.md` — the only vocabulary. Banned words are enforced by `tests/test_guard_rule4.py`.
2. `docs/alpaca-facts.md` — what we verified at Alpaca and when. Add to it, dated, whenever you verify something new.
3. `README.md` — phase status and the Phase 0 done-criterion.

## The seven rules (each one is a v1 scar — never relax them without asking Noah)
1. **Alpaca is the source of truth.** The SQLite store is derived; `atlas resync` rebuilds it. Never make the store the record.
2. **Store facts, compute metrics.** No `return_pct`, P&L or win-rate column, ever. `test_store_has_no_metric_columns` guards this.
3. **Glossary before schema.** New concept → add to GLOSSARY.md in the same commit as the code.
4. **No test touches a production path.** Tests use the FakeBroker and a temp `ATLAS_HOME`; `config.atlas_home()` refuses otherwise. Never add a test that reaches `paper-api.alpaca.markets` or `~/.atlas`.
5. **Every threshold carries its reasoning in a comment**: what it admits, what it rejects, what distribution it came from.
6. **A zero needs a denominator.** Every loop reports attempted / succeeded / skipped with reasons, via `runs`.
7. **Failure domains are isolated.** A data outage in one horizon must not stop the other.

## Working rules
- Report a number only if you read it from a file or an API **this run**. Paste the command and its output.
- Watch a test fail before calling it passing. Say which test failed and why before your fix.
- When you find a defect, grep for its shape before fixing the instance; report the count of sites.
- Never run two test runners concurrently. `make test` only.
- Credentials: `~/atlas-keys/alpaca-paper.env`, mode 600, read by `atlas/config.py`. Never print, echo, log or paste a key. The live Alpaca URL appears nowhere in this repo — a test checks.
- Paper only. Nothing here talks to a funded account. Alpaca is the paper broker; the funded broker will be Robinhood via MCP, behind the same `Broker` protocol. No PDT or settlement rules in Atlas (operator decision, `docs/alpaca-facts.md`).
- Commit at the end of every queue item with a message that states what changed and what evidence you saw.

## Grade your own report against the v1 defect classes before sending it
- "pre-existing / unrelated" asserted without measuring
- shape-before-function verification ("imports fine", "syntax valid")
- same-name collisions (check the glossary)
- summary-statistic claims that don't survive their own diff
- "not found" without two named searches

## Layout
```
atlas/config.py       paths, credentials, paper URL, rule-4 guard
atlas/fees.py         dated fee schedule, applied to every fill
atlas/execute/        types · broker (AlpacaPaper, FakeBroker) · guard (spendable) · stocks (enter / exit)
atlas/record/         store (facts only) · reconcile (pull_facts / snapshot / reconcile / resync)
atlas/measure/        pnl — computed from fills
atlas/cli.py          status · sync · reconcile · resync · smoke · close · front
atlas/data, picker, sizing, app   empty until their phase (README table)
```
