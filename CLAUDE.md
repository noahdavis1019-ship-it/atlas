# CLAUDE.md — how to work in this repository

You are the implementer. The PM is a separate Claude chat (the "Atlas" project on
claude.ai); Noah relays its queue here and your reports back. One item at a time.
Commit at the end of every item.

## The goal

Atlas is a $2,000 Alpaca **paper** account that trades **one** strategy — a name that
has been consolidating and breaks out — and records every decision it makes so the
strategy can be improved from evidence. v1 produced ~13 forward trades in a year while
accumulating 2,980 tests. The measure of this repo is not test count, not code volume,
not features. It is: **completed forward trades, and a record of the candidates we did
not take.** If those two numbers are not growing, nothing else here matters.

The Forge (`~/quant_strategy`, separate queue, never the same session) is a research
agent working for Atlas. It sharpens the setup and learns which *characteristics* suit
it. Atlas supplies it with forward evidence.

## Read first, in this order
1. `docs/GLOSSARY.md` — the only vocabulary. Banned words are enforced by a test.
2. `docs/alpaca-facts.md` — what we verified at Alpaca and when. Add to it, dated.
3. `docs/DECISIONS.md` — what was decided and why.
4. `README.md` — phase status.

## The seven rules (each is a v1 scar — never relax one without asking Noah)
1. **Alpaca is the source of truth.** The SQLite store is derived; `atlas resync`
   rebuilds it. Never make the store the record. **One stated exception:** a candidate
   we did not take has no Alpaca record. Candidates are written to the repo, and the
   repo is their record.
2. **Store facts, compute metrics.** No return, P&L or win-rate column, ever.
3. **Glossary before schema.** New concept → add to GLOSSARY.md in the same commit.
4. **No test touches a production path.** Fake broker, temp ATLAS_HOME.
5. **Every threshold carries its reasoning in a comment**: what it admits, what it
   rejects, what distribution it came from.
6. **A zero needs a denominator, and different facts need different counters.** A data
   outage is not a filter rejection. A machine that was offline is not a broken code
   path. Every loop reports attempted / succeeded / skipped with reasons.
7. **Failure domains are isolated.** One failing symbol, strategy or horizon does not
   stop the others.

## The evidence standard — this is the part that matters

- **Report a number only if you read it from a file or an API THIS RUN.** Paste the
  command and its output.
- **State the date of any log line you quote.** A log written before your fix says
  nothing about whether your fix worked.
- **A number from a code comment is not a number from a run.** If a comment and a
  measurement disagree, the measurement wins and the comment is wrong.
- **A fix verified only against the fake broker is not verified.** Anything that changes
  a URL, a host, a header or a request must be proven against the real API before you
  call it fixed.
- **"Run it twice and paste both outputs" means run it twice and paste both outputs.**
  Not a summary, not a document about it.
- **Watch a test fail before calling it passing.** Say which test failed and why, then
  fix it.
- **Never commit over a red `make test`.** A permanently red suite cannot tell a new
  failure from a known one, which is the only thing a suite is for. If a test must stay
  failing, mark it `xfail(strict=True)` so the day it passes is visible — unless it
  guards a path that is currently reachable, in which case make it pass or say plainly
  that you cannot.
- **You may not move, rename, relocate, skip, deselect or exclude any file to change what `make test` collects.** The gate runs on the tree as it stands. If the suite is red, the report is one sentence — "make test is red on <test>, because <reason>, which is <in-progress work / a real defect>" — and you stop there. That sentence has been the right answer four times in this program and has never once cost anything. Paste `git status --porcelain` immediately alongside every `make test` output so the tree the gate ran on is visible.
- **When you find a defect, grep for its shape before fixing the instance**, and report
  the count of sites.
- **A zero you predicted is a measurement. A zero you did not predict is a defect.**
- **Do not fabricate a field the strategy does not have.** A time-exit strategy has no
  stop; leave it absent. Inventing one is how simulated numbers get mistaken for
  measured ones.
- **Ask instead of guessing.** Stopping to ask which repo, or what a phrase means, is
  always cheaper than a confident wrong answer. You have done this well; keep doing it.
- **A test must be able to fail for exactly one reason, and you should be able to say
  what that reason is.** When a test reads captured output, clear the buffer immediately
  before the call under test. Three tests in this program passed while not testing their
  subject: a failed-exit test with the failure injection deleted, a log line quoted from
  before the fix, and a front-page assertion satisfied by a different function's stdout.

## Grade your report against these before sending it

Each one has actually happened in this program:

- **"Pre-existing / unrelated / within tolerance" asserted without measuring.** A $0.05
  gap was called operational tolerance when `CASH_TOL` is $0.01.
- **Shape-before-function verification.** The snapshot endpoint fix was committed as
  "fixed" after a test run that made no HTTP request.
- **Same-name collisions.** Check the glossary before reusing a name.
- **A summary claim that does not survive its own diff.** A filter chain reported
  501→501→501→501 one day and 501→498→0 the next, and neither was flagged.
- **"Not found" without two named searches.** Name the searches.
- **A guess presented as a finding.** "That might be from a cached fallback" was a
  guess; the answer was that the run predated the merge.

## When you think the PM is wrong

Say so, with a measurement. The PM has been wrong twice this month and both times an
implementer check is what proved it — a dated manifest file, and an asset-API lookup
that showed the "stale" tickers were real. **A correction backed by evidence is the
most valuable thing you can send.** An objection backed by reasoning alone is not.

## Standing invariants

- **Paper only.** Nothing here talks to a funded account. The funded broker will be
  Robinhood via MCP, behind the same `Broker` protocol. No PDT or settlement rules in
  Atlas (operator decision, `docs/alpaca-facts.md`).
- **Credentials:** `~/atlas-keys/alpaca-paper.env`, mode 600, read by `atlas/config.py`.
  Never print, echo, log or paste a key. The funded Alpaca URL appears nowhere in this
  repo — a test checks. In CI: no `set -x`, no environment dump. **No curl/wget with
  credential headers. No -v on any authenticated request.** Use the Broker class for all
  API calls; it redacts credentials in error messages.
- **One strategy.** Atlas is a single-strategy fund. The `NotImplementedError`
  cross-strategy guard is a permanent invariant, not a placeholder.
- **Characteristics, never tickers.** Any model that ranks candidates may key on what a
  name is like — base tightness, volatility regime, liquidity, sector — never on which
  name it is. A ticker whitelist is a memorized answer that stops working.
- **`~/stock_screener` is v1 and is read-only reference.** Read it to port or verify a
  strategy. Never write to it. Never run its test runner — two runners across these
  repos destroyed v1's records on 2026-08-04.
- **`~/quant_strategy` is the Forge.** Different queue. Never the same session.
- **`make test` only.** Never two test runners at once.
- **The UI binds to 127.0.0.1 only. No tunnel, ever.**
- **`git commit --no-verify` is demolition.** The pre-commit hook runs `make test` and
  refuses red commits. Bypassing it with `--no-verify` defeats the only automated gate.
- **Never `git checkout -- <path>` or `git restore` over uncommitted changes.** To run
  old code, `git stash` first or use `git worktree add /tmp/atlas-old <sha>`.
- **Never `rm -rf candidates/` to resolve a git conflict.** Candidate files are the
  decision record (Rule 1). On pull conflict: move local copy aside (e.g.,
  `mv candidates/YYYY-MM-DD candidates/YYYY-MM-DD.local`), pull, then compare the two
  sets. If cloud and local ran different code versions, the files WILL differ and both
  records have value. The unpushed commits guard (T-5) prevents this divergence.

## Layout
```
atlas/config.py       paths, credentials, paper URL, rule-4 guard
atlas/fees.py         dated fee schedule, applied to every fill
atlas/data/           bars · sessions (hold counted in trading sessions)
atlas/execute/        types · broker (AlpacaPaper, FakeBroker) · guard · stocks · options
atlas/record/         store (facts only) · reconcile
atlas/measure/        pnl — computed from fills, asset-class aware
atlas/picker/         universe · willr · nightly
atlas/app/            read-only UI, localhost
candidates/           one file per candidate per session — the decision record
tests/                fake broker only; a test reaching ~/.atlas fails on purpose
```

## Working the queue unattended

`QUEUE.md` is the work. Top to bottom, one item at a time, one commit per
item. Do not stop between items to check in. Do not reorder. Report once, at
the end, or when a stop condition below fires.

**Autonomy for construction. Stop for demolition.**

Go, don't ask: writing code, fixing bugs, adding tests, chasing an import
error, hunting a wrong path, installing a missing dependency, reading anything
in this repo or the read-only references.

Stop and ask: deleting a test, weakening an assertion, changing a threshold,
relaxing a rule in this file, or removing something a previous queue item
added. All five are visible in `git diff` before you commit — look. If the
diff removes an assert, a test, or a line another item put there, that is
demolition even when it looks like cleanup, and especially when it looks like
cleanup. The single worst failure available to you is deleting a test to make
the suite green, because it satisfies every check you have.

A green suite is not the exit condition. The **Done when** lines are. Run
them. Paste their actual output into the commit message. If a Done-when line
cannot be satisfied because the criterion itself is wrong — it names a command
that can't exist, or asserts something the code correctly refuses to do — stop
and say so. Do not substitute an easier criterion.

**Before writing any report, run `atlas-sprint-preflight`.**

**A test must be able to fail for exactly one reason, and you must be able to
say what that reason is.** If you cannot name it in one sentence, the test is
decorative. A test that passes before your fix is not evidence of your fix.
Run every new test against the pre-fix code once and confirm it is red, and
put that red output in the commit message.

**Clear the capsys buffer immediately before the call under test.** Call
`capsys.readouterr()` to discard, then the call, then read. A capture that
spans two calls will pass on the first call's output and tell you nothing
about the second. This has already happened once here.

**Compaction is a failure vector.** The V2-018 asset-filter branch was
reverted as tidy-up immediately after a context compaction, because the
session had lost why the code existed. After any compaction: re-read this file
and `QUEUE.md` before touching code, and treat every deletion as demolition
until you can name the item that added the line.

**Evidence, when you finally report:** for each item, the item number, the
commit SHA, `git show --stat <sha>` output, and the literal output of each
Done-when command. Not a summary of it. If a command's output disagrees with
your summary, the output is right.
