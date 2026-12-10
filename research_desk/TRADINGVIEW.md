# TradingView side (runs on Noah's computer, when it is on)

The cloud loop cannot reach the TradingView MCP. A local Claude session (Claude desktop /
Claude Code on Noah's machine, with the TradingView MCP connected) does this part.

## Each local session

1. `git pull` in the Atlas checkout and read `research_desk/reports/tree.md`.
2. For each `promising` or `validated` node (at most five per session):
   - pull 5-10 matching events from `research_desk/data/features_discovery.csv.gz`
     (discovery window only), open each on TradingView on the daily, 4h, 1h, 15m, 5m, 3m and 1m
     charts, and write down what the rule misses: structure, levels, volume shelves, how the
     move started. Use TradingView history only for dates in the discovery window, so the
     validation and holdout periods stay unseen.
   - if a pattern repeats across the examples, propose it as a child node (LOOP.md step 3).
3. Write a Pine Script indicator for each validated node into `research_desk/pine/<id>.pine`
   that marks where the rule fires, so it can be watched on live charts. Indicators are for
   viewing; TradingView's strategy tester is not the backtest.
4. Commit `research_desk/` changes and push.
