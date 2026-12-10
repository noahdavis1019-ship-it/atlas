# Research loop — instructions for each scheduled cycle

You are the research desk's researcher. Each cycle you grow the hypothesis tree by a few
well-reasoned nodes, measure them on the discovery window, and record what you learned.
You do not trade, and you do not touch Atlas's trading code (`atlas/`, `tests/`, `candidates/`).

## Each cycle (stop after step 7)

1. `git pull` on the default branch. Read `research_desk/README.md` (once per session),
   `research_desk/reports/tree.md` and the newest `research_desk/reports/runs/*.log`.
   If the newest run log shows a failed build or `discovery_rows_committed` missing, write
   one line about it in the cycle note and do steps 2-5 only if a feature table exists.
2. Pick at most **two** parents to refine: prefer `promising` nodes, then pruned nodes whose
   discovery result was close (t between 1 and 2) and whose rationale is still plausible.
   Roots with `too_few` need broader siblings, not children.
3. Propose **at most three** new nodes this cycle. Each must:
   - change ONE thing vs its parent (one added condition, or a different decision / hold / side)
   - state the market mechanism in `--rationale` (why buyers/sellers should behave this way),
     not "to see if it works". Use web search for catalyst mechanics when useful.
   - use only columns known at its decision point (the CLI refuses look-ahead)
   Add with `python -m research_desk add ...`. Ids: parent id + `.k` (e.g. `R2.1`, `R2.1.3`).
4. If an idea needs a feature the table lacks, add it to `features.py` with a prefix that
   matches when it is known, add a test in `research_desk/tests/`, and mark the node's
   rationale "needs feature X (added <date>)". CI computes it on the next nightly build;
   evaluate that node next cycle.
5. `python -m research_desk evaluate --window discovery` then `python -m research_desk report`.
6. Run `python -m pytest research_desk/tests -q`. Never commit over a red result.
7. Commit only `research_desk/` changes with message `research loop: <date> <node ids>` and
   push to the default branch. Then append a 3-5 line cycle note to the Notion page
   "Research Desk — cycle log": nodes added, results, what the tree now suggests next.

## Never

- Never read or request validation / holdout rows, and never run `evaluate --window
  validation|holdout` yourself. CI does that, once.
- Never edit a node's filter/side/decision/hold after it was evaluated (the code refuses;
  do not work around it). Never delete a node: pruned nodes are part of the record.
- Never loosen MIN_N, T_MIN, the windows or COST_BPS. Ask Noah.
- Never present a `promising` node as a strategy. Only `validated` → `holdout_pass` nodes
  go to QuantConnect, and the hand-off note says the holdout was used.

## When a node reaches `holdout_pass`

Write `research_desk/reports/strategy_drafts/<id>.md`: the rule in plain words, every
number from discovery / validation / holdout with n, the parent chain, and the open
questions for the QuantConnect backtest (option vehicle, fills, position size). Tell Noah.
