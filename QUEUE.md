# QUEUE.md

Worked top to bottom. One item at a time. One commit per item.
An item is done when every line under **Done when** produces the stated
output on a clean checkout. Not when you believe it works.

Before writing any report, run `atlas-sprint-preflight`.

---

## Roadmap freeze (operator-ratified 2026-09-22)

Work order: **U → V → Q-6 → B → L**

Q-6 moved ahead of B because the laptop scheduler cost trading days; Q-6 is
strategy-agnostic. Nothing else until L is done. Q-5 is folded into V-5;
Q-6 stays as written.

---

## V — remaining

V-4. NIGHTLY WRITES CANDIDATES ON TRADING DAYS. Wire the recorder into
nightly. Every crossing gets a file with the V-3 schema (features,
strategy_version):
  - entered -> taken: true, no reason_not_taken
  - accepted but pending at the open -> taken: true (submitted_pending is
    not a refusal)
  - already in the portfolio -> already_held
  - all slots full -> position_limit_reached
  - below the slot cutoff -> ranked_below_cutoff
  - broker refused the order -> order_refused
This REVERSES Q-2's "entered symbols get no file", authorized by Noah
2026-09-21 because the learner needs features of taken trades too. Replace
that Q-2 test with its opposite and say so in the commit message; that is the
only test deletion allowed.
Dry-run writes nothing. A universe_incomplete run writes candidates but marks
each file incomplete: true.
Tests, red first: 3 crossings, 1 slot -> 3 files, one taken:true; an
already-held symbol -> already_held; a broker refusal -> order_refused and
the loop continues (rule 7); a trading-day run never writes market_closed.
Update atlas opportunity to read taken from the file and cross-check it
against Alpaca fills; any disagreement is its own counted line, never
silently resolved. git push.

V-6. PROVE IT ON A REAL RUN. Paste: ls candidates/<that date>/ | wc -l;
the nightly report line (crossed count); one taken:true file and one
not-taken file, in full; grep -rl "pnl_pct\|r_multiple\|outcome:\|win:"
candidates/ | wc -l. File count must equal crossed. Commit the files as
"candidates: <date> nightly" and push. If the run didn't fire, say so and
wait; do not simulate it.

---

## Q-1 — Glossary before schema (rule 3)

Four failure words now exist in code and print on the front page:
`universe_empty`, `broker_unreachable`, `crashed`, `asset_filter_failed`.
Rule 3 says the glossary comes first. It did not. Write it now.

Each entry states: what happened, what did NOT happen (the thing it is most
often confused with), which counter it increments, and the exit code.

Done when:
- `test -f docs/GLOSSARY.md` exits 0
- `for w in universe_empty broker_unreachable crashed asset_filter_failed market_closed; do grep -q "^## $w" docs/GLOSSARY.md || exit 1; done` exits 0
- `awk '/^## Recording/,/^## UI/' docs/GLOSSARY.md | awk '/^## /{s=$2} /Not to be confused with/{print s}'` prints exactly: universe_empty, asset_filter_failed, broker_unreachable, crashed, market_closed
- `make test` exits 0

---

## Q-2 — The candidates recorder  (was V2-011b Part A)

Rule 1's one stated exception: a candidate we did not take has no Alpaca
record, so the repo is the record. Every symbol the nightly evaluates and
does not buy gets a file. Schema is the v1 vault's frontmatter, minus the
outcome fields — those are unknown at write time and a null is a lie we will
later mistake for a measurement.

Write to `candidates/YYYY-MM-DD/TICKER-YYYY-MM-DD.md`. Frontmatter fields:
`ticker date strategy rank score entry_price_ref sector reason_not_taken`.
`reason_not_taken` is one of a closed set: `ranked_below_cutoff`,
`position_limit_reached`, `already_held`, `order_refused`. Any other value is
a bug, not a new category.

Do NOT write `pnl_pct`, `r_multiple`, `outcome`, `win`, or `exit_price`.
Outcomes are computed on read in Q-4, from Alpaca.

Done when:
- `make test` exits 0
- a unit test drives the recorder with a fixture report and asserts the
  written file count equals `evaluated - entered`
- `grep -rl "pnl_pct\|r_multiple\|outcome:\|win:" candidates/ | wc -l` returns 0
- a test asserts the recorder raises on a `reason_not_taken` outside the
  closed set
- a test exists that fails if the recorder writes a file for a symbol that WAS
  entered, and you can state in one sentence the single reason that test can
  fail
- atlas scan on a frozen Saturday clock writes candidates/<that date>/ with one
  file per crossing, and `ls candidates/<that date>/ | wc -l` equals the crossed
  count from the same run's report. Run against real universe once and paste
  directory listing and one complete candidate file.

---

## Q-3 — Split the scanner from the executor

Seven-day scanning. Sunday night through Friday night the scan runs. Only on
a session where the market will open does anything submit.

The split is structural, not a flag: `atlas scan` evaluates and records
candidates and submits nothing — it has no code path to `submit_market`.
`atlas nightly` calls the scanner, then executes. A weekend or holiday run
calls `atlas scan` only.

Done when:
- `make test` exits 0
- `grep -rnE "\.(submit_market|submit_order)\(" atlas/picker/scan.py | wc -l` returns 0
- a test asserts `cmd_scan` against a FakeBroker whose `submit_market` raises
  `AssertionError("scanner must not trade")` completes successfully and writes
  candidate files
- a test with a frozen Saturday clock asserts `atlas scan` exits 0, writes
  `candidates/<that Saturday>/`, and records `submitted: 0` with
  `reason: market_closed`
- `grep -q "^## market_closed" docs/glossary.md` exits 0, distinguished from
  `broker_unreachable`

---

## Q-4 — `atlas opportunity`  (was V2-011b Part B)

The learning loop's read side. Computed, never stored (rule 2). For a window,
join the candidate files against Alpaca's filled orders and the bar data:

- taken vs not-taken forward return at the strategy's hold horizon
- Spearman rank correlation between our rank and realized forward return,
  with n and the p-value
- the count of candidates whose forward bars are missing, reported as its own
  number — a missing bar is not a zero return (rule 6)

Done when:
- `make test` exits 0
- `atlas opportunity --since 2026-09-01` prints all three, each with its
  denominator
- `grep -rn "INSERT\|UPDATE" atlas/picker/opportunity.py | wc -l` returns 0
- a test with a hand-built fixture of 10 candidates, 3 of them missing bars,
  asserts the correlation is computed over 7 and the missing count is 3

---

## Q-5 — Alphabetical tie-break is a systematic bias

Equal scores currently resolve by symbol order, so A-names are structurally
favored. Add a secondary key — the one with the tighter recent range, or,
failing a defensible one, a seeded deterministic hash of `symbol + date` so
the bias is at least unbiased across days.

Done when:
- `make test` exits 0
- a test builds 26 candidates with identical scores across two dates and
  asserts the selected set differs between the dates
- the chosen key's reasoning appears in a comment stating what it admits and
  what it rejects (rule 5)

---

## Q-6 — GitHub Actions migration  (was V2-019)

Only after Q-1 through Q-5 are green. Rule 1 makes the runner disposable:
`atlas resync` at the start of every run is the state. No cache step.

Cron `0 11 * * 1-5` for the executing run — 11:00 UTC is 07:00 ET under EDT
and 06:00 ET under EST, both inside the pre-09:28 window, so one expression is
correct year-round and no DST branch exists to get wrong.
Cron `0 2 * * 0,1` for the weekend scan-only runs — Sat and Sun 22:00 ET under
EDT (21:00 under EST). `0,6` is wrong (scans Fri and Sat 22:00 ET, misses Sunday).

Candidate files are committed back by the workflow. That is the record.

**G-5 workflow specification:**

`.github/workflows/nightly.yml` with:
- **schedule:**
  - cron `0 11 * * 1-5` — 11:00 UTC = 07:00 ET under EDT, 06:00 ET under EST
  - cron `0 2 * * 0,1` — Sat/Sun 22:00 ET under EDT, 21:00 under EST (scan-only)
- **workflow_dispatch** inputs:
  - `mode`: choice of nightly|scan|dry-run (default: dry-run)
  - `force_fail`: boolean (default: false)
- **concurrency:** group `atlas-nightly`, cancel-in-progress: false
- **permissions:** contents: write (only)
- **env:**
  - `ATLAS_HOME`: `${{ runner.temp }}/atlas-home`
  - `ALPACA_API_KEY_ID`: `${{ secrets.ALPACA_API_KEY_ID }}`
  - `ALPACA_API_SECRET_KEY`: `${{ secrets.ALPACA_API_SECRET_KEY }}`
  - No other ALPACA or APCA variables
- **steps:**
  1. actions/checkout@v4
  2. actions/setup-python@v5 (version: '3.13')
  3. Create venv and `pip install -e .`
  4. `atlas resync` (rebuilds store from Alpaca)
  5. Run `atlas nightly` (or scan/dry-run per mode input)
  6. Exit 1 if force_fail is true (for testing failure notifications)
  7. Commit `candidates/` back if changed (git config, add, commit, push)
  8. `atlas front` (displays summary)
- **Security:** NO actions/cache, NO `set -x`, NO env dumps, NO credential echoes

Done when:
- `python -c "import yaml; yaml.safe_load(open('.github/workflows/nightly.yml'))"` exits 0
- `grep -c "set -x" .github/workflows/*.yml` returns 0
- `grep -rn "ALPACA\|APCA" .github/workflows/*.yml | grep -v "secrets\." | wc -l` returns 0
- `grep -c "atlas resync" .github/workflows/nightly.yml` is at least 1
- `grep -c "actions/cache" .github/workflows/*.yml` returns 0
- one manual `workflow_dispatch` run completes and its log's last line is the
  front-page summary
