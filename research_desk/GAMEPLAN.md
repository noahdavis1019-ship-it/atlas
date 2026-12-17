# Game plan: bias first, entries second (Noah, 2026-12-13)

"Start broader first before looking at 1min data, find a consistent bias, then start to
look for entries ... this can be for option accounts for swinging trades as well."

The tree stays the method at every stage: each node changes one thing versus its parent,
is measured on discovery, and must pass the same gates before it sees validation (once)
and holdout (once). Nothing below loosens those gates.

## Stage 1: find a consistent bias (daily bars, every gap)

**Universe (2026-12-13):** any liquid US stock, not just today's S&P 500. That means every
listed stock or ETF, active or delisted, that averaged $20M a day in some month since 2023.
Each gap must also pass that bar on the 20 sessions before it, so no look-ahead. SPY is
only the yardstick that market moves are subtracted with.

Question: after a ±3% gap, which way does the stock drift, over what horizon, and under
what conditions? There are no entries yet: enter at the gap day's open (`dopen`) or close
(`dclose`).

- **Table:** `research_desk/data/daily_discovery.csv.gz` has one row per gap (~11.7k events,
  every gap from 2024 on), built from daily bars only. A gap does not need a minute file to
  be studied here.
- **Holds:** eod (dopen only), then d1, d2, d5, d10 and d20 sessions. d10/d20 are the
  option-swing horizons. The outcome is measured on the stock and SPY-adjusted with the
  stock's beta.
- **Features known at the open (`pre_`):**
  - gap size (`gap_pct`) and gap versus ATR (`pre_gap_atr`)
  - trend (`pre_above_ema20/50`, `pre_ema20_vs_50`, `pre_ret5/20`) and distance from the
    52-week high (`pre_dist_hi252`)
  - volatility (`pre_atr_pct`), beta (`pre_beta`), liquidity (`pre_avgvol20`)
  - the prior day's range and close location
  - catalyst (`web_cat`, from the catalyst lane)
- **Features known at the close (`d0_`, dclose only):**
  - close location in the day's range (`d0_close_pos`)
  - whether the gap held (`d0_gap_held`)
  - open-to-close move with the gap (`d0_ret_oc_with_gap`)
  - relative volume (`d0_relvol`)
- **Tree:** `research_desk/tree/bias_nodes.json`, using the `--stage bias` flag on seed,
  add, split, evaluate and report.
  - The roots are `B-dopen-<hold>` and `B-dclose-<hold>`: all gaps, traded with the gap.
  - The cuts go in this order, one per level:
    1. **Direction (`gap_dir`).** Up and down gaps are different animals. Always cut this first.
    2. **Regime:** trend (`pre_above_ema50`, `pre_ret20`), then size (`gap_pct`,
       `pre_gap_atr`).
    3. **Catalyst (`web_cat`)** once enough gaps are tagged; otherwise liquidity/beta.
    4. **dclose only: day-0 action** (`d0_close_pos`, `d0_gap_held`, `d0_relvol`).
  - Depth is 4 at most. Deeper cuts fit noise; the tree's scan counter shows the cost.
  - Side: a negative `with_gap` result is an `against_gap` (fade) node. Add it as a sibling;
    don't flip the existing node.
- **"Consistent" means passing every gate, not just a good mean:**
  - n ≥ 30
  - date-clustered t ≥ 2 (5-day holds cluster by week, 10/20-day holds by month, because
    overlapping holds share the same market path)
  - both halves positive
  - still passes without the 2025-03/04 crash
  - beats both the control and the parent
- **Graduation:** promising → validation on 2025-07..12 (one look) → holdout on 2026+ (one look).
  A bias that reaches `validated` is reported to Noah.

## Stage 2: entries, only under a validated bias

The entry tree (`research_desk/tree/nodes.json`, minute data) only grows children whose
filter starts with a validated bias's conditions and keeps its direction and hold.

- **Entries to test:** pullbacks to VWAP, POC/VAH/VAL, big-delta levels and gap 50%, plus
  option-flow confirmation (`or15_opt_cp_with_gap`, `pre_opt_cp_prev`).
- **The bar to beat:** an entry must beat the bias's plain `dopen`/`dclose` entry with the
  same hold. A fancy entry that does worse than buying the open is noise.

## Stage 3: vehicle and backtest

| Bias horizon | Vehicle |
|---|---|
| eod | stock or 0–5 DTE options; out by the close |
| d1–d5 | options ~2–4 weeks to expiry, or futures for index-like names |
| d10–d20 | options 30–60 DTE: time decay matters less than direction |

A bias that passes holdout gets a QuantConnect backtest with real option prices
(spreads, theta), then paper. Atlas stays paper-only and the desk never trades.

What goes to QuantConnect (2026-12-16). The holdout gate is mean > 0 and stays as it was
set before any holdout was read. Two things it does not show decide the QC queue:
- **Holdout t_day >= 1.** B-dclose-d5.1.1 (+15.7, t_day 0.21) and B-dclose-d5.1.3 (+3.3,
  t_day 0.07) passed the gate with an edge that had faded to zero; they do not go to QC.
- **Vehicle from the outcome, not the horizon table.** Check the unhedged return first.
  The gap-up fade earns relative to SPY (unhedged short about flat), so it is a
  short-stock / long-beta-x-SPY pair; puts would not capture it.

## Lanes

- **swing:** bias roots `B-dclose-*` and `B-dopen-d5/d10/d20`. Owns the option-swing horizons.
- **scalp:** bias roots `B-dopen-eod/d1/d2`. Builds Stage 2 entries under any validated
  scalp-horizon bias.
- **catalyst:** keeps tagging gaps (`web_cat`) so the catalyst cut has data, and proposes
  `web_cat` children under promising bias nodes.

## Data still filling

- Minute files cover ~half the gaps, and option flow covers 365. Both grow with each
  nightly build. The bias stage does not need either.
- Builds are blocked until GitHub Actions runs again: the billing problem, or the repo
  going public. The first build after that writes `daily_discovery.csv.gz`.

## Scalp stage (intraday, every session)

Separate tree (`--stage scalp`, tree/scalp_nodes.json). Not tied to gaps: every regular session of the liquid list in config.SCALP_SYMBOLS.

- Decision times t0945 … t1530; entry at the open of the decision bar; exits at +15/30/60 min or the close, never past 16:00.
- Features `sc_*` use only bars before the decision bar (move from open, VWAP distance in ATR, range position, relative volume, 30-min move, gap, SPY move, minute, weekday).
- Wider signal set (37 `sc_*`): opening-range position and breakout (15/30 min), RSI-14 on 1- and 5-minute closes, EMA 9/21 spread, 5/15-minute returns, Bollinger z, realized-vol ratio vs the same minutes of the last 20 days, volume spike, up-bar share, distance to prior high/low/close, gap filled, premarket move and premarket relative volume, prior range and NR7, 5-day return, distance to 20-day high, relative strength vs SPY, QQQ move, day of month, month end, opex.
- Expanded to 131 `sc_*` (scalp.py `minute_extras`, `calendar_flags`, `add_cross_features`): more TA (RSI-7, Connors RSI-2, stochastics, MACD, EMA 20/50, CCI, Aroon, Bollinger width), price structure (VWAP slope/crosses/time above, high/low of day age and distance, opening drive, 5/60-min ranges, trend R², Kaufman efficiency, autocorrelation, skew, variance ratio, candle shape), volume (last-30 relvol, volume trend, OBV share, up/down volume, point of control), daily context (ADV, ATR regime, Garman-Klass, prior candle, 20/60-day returns, distance to 20/50-day averages, daily RSI, streaks, inside day), premarket range and levels, market and cross-section (SPY/QQQ/IWM moves, breadth, ranks, 20-day beta, relative strength), calendar (holidays, turn of month, quarter end, triple witching), and each name's own history at that decision (continuation rate, z-scores).
- With 131 signals, chance splits are guaranteed in discovery; validation and holdout (each used once) are what keep them out. Expect most discovery passes to die at validation.
- Next data to add when a node needs it: earnings days (catalyst tags), FOMC/CPI days, VIX level.
- `with_gap` here means momentum: trade in the direction of the open→decision move. Negative means reversal.
- Costs: 3 bps per round trip (SCALP_COST_BPS). Same gates as the other trees: discovery t_day ≥ 2, validation once, holdout once, judged per day.
- Same path to QC: holdout_pass with holdout t_day ≥ 1.


## Futures, options and penny stocks (Noah 2026-12-17)

"It could be swing trades as well but focused on futures or options or penny stocks."

1. **Futures (built, proxy.py, `--stage proxy`).** Alpaca has no futures data, so the scalp and bias trees run on ETF proxies (config.FUTURES_PROXY: SPY/QQQ/IWM/DIA → ES/NQ/RTY/YM, GLD → GC, SLV → SI, USO → CL, UNG → NG, TLT → ZB). A proxy node that passes holdout goes to QC on the continuous contract, with futures costs (about 1 tick plus fees per round trip).
2. **Penny stocks (built, penny.py, `--stage penny`).** Rules: $1–$5 unadjusted prior close, at least $2M a day, |gap| at least 10% (about one ATR for these names). Costs are each row's Corwin-Schultz spread estimate plus 10 bps. Original plan: Same gap and bias machinery with its own table: $1–$5 unadjusted, at least $2M daily dollar volume, costs taken from each name's own spread (not 10 bps). Long setups lead, because most shorts under $5 can't be borrowed. Its own tree, so the >$5 results are untouched.
3. **Options (after).** These are the vehicle for nodes that already passed holdout, not a separate search: Alpaca option bars (from Feb 2024) price the same signal as a call or put spread at the entry and exit times. A node goes to QC options only if the option version beats the stock version after spreads. The gap-fade lesson stands: an unhedged short is flat, so plain puts on it don't work.


The workflow is organized as a desk: see DESK.md for seats, the order flow from pitch to QC, and the daily rhythm.
