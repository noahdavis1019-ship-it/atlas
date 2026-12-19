"""Research desk settings. Every threshold carries its reasoning (Atlas rule 5).

The research desk is separate from Atlas's single trading strategy. It searches for
catalyst -> price relationships and never places an order.
"""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# Time windows. The split is what keeps a search over hundreds of ideas honest.
#
# DISCOVERY  : the research loop may look at these rows as often as it likes.
#              Only this window's feature rows are committed to the repo.
# VALIDATION : only CI sees these rows (they live in the CI cache, never committed).
#              A "promising" node is tested here automatically, pass/fail only.
# HOLDOUT    : tested at most ONCE per node, only after it passed validation.
#              A node that fails holdout is dead; it cannot be re-tuned and retried
#              under the same id.
# WARMUP     : daily / hourly history needed before DISCOVERY starts so that a
#              50-day EMA on 2024-01-02 is computed from real data.
# ---------------------------------------------------------------------------
WARMUP_START = date(2023, 1, 3)
DISCOVERY = (date(2024, 1, 1), date(2025, 6, 30))
VALIDATION = (date(2025, 7, 1), date(2025, 12, 31))
HOLDOUT = (date(2026, 1, 1), date(2099, 12, 31))  # grows as new sessions arrive

WINDOWS = {"discovery": DISCOVERY, "validation": VALIDATION, "holdout": HOLDOUT}

# ---------------------------------------------------------------------------
# Catalyst event definition
# ---------------------------------------------------------------------------
# GAP_MIN = 3%: Noah's starting point (2026-12-10). The first run (2026-12-10) measured
# |gap| p95 = 2.3%, p99 = 5.1% for S&P 500 names, so 3% keeps roughly the top 2-3%
# of opens: real repricings, not overnight drift. A starting point, not a belief:
# nodes may filter on gap_pct for larger gaps.
GAP_MIN = 0.03

# A news-only event (gap below GAP_MIN) needs a categorized headline between the
# prior close (16:00 ET) and the open (09:30 ET). Uncategorized headlines
# ("other") do not create an event on their own: they are too frequent to mean
# anything, but they are still recorded on gap events.
# NEWS_ONLY_EVENTS = False: the study starts from gaps (Noah, 2026-12-10). A headline
# without a 3% gap is recorded on gap events but does not create an event by itself;
# this keeps the minute-bar budget on the setups being studied.
NEWS_ONLY_EVENTS = False
NEWS_ONLY_CATEGORIES = {"earnings", "guidance", "analyst", "fda", "mna", "contract", "offering", "legal"}

# ---------------------------------------------------------------------------
# Pullback entries (features.LEVELS)
# ---------------------------------------------------------------------------
# Scan for a pullback from 09:45 (after the 15-minute opening range is known) to
# 15:00 (later fills leave under an hour for a same-day scalp to work).
PB_SCAN_START_MIN = 9 * 60 + 45
PB_SCAN_END_MIN = 15 * 60
# STOP_ATR = 0.25: the stop sits a quarter of the daily ATR beyond the fill. For a
# 2% ATR name that is ~0.5%, about the noise of a few 1m bars, so a level that held
# is not stopped by ordinary wiggle, while a level that broke exits early. The
# no-stop outcome (eod) is recorded beside it so the stop's effect is measured.
STOP_ATR = 0.25

# ---------------------------------------------------------------------------
# Evaluation gates
# ---------------------------------------------------------------------------
# COST_BPS = 10: subtracted from every stock round trip. Covers a ~2-5bp spread
# on S&P names plus slippage at the open, when spreads are widest. Options are
# NOT modeled here; options expression is QuantConnect's job once a node is a
# coded strategy.
COST_BPS = 10.0

# MARKET_ADJUST = True: nodes are scored on SPY-adjusted returns (stock return minus
# beta x SPY over the same window, market.py) so a 1-5 day hold in a rising market,
# or many gaps on one market-wide day, cannot pass as a setup. Raw results are kept
# beside them (results.<window>.node_raw). Noah, 2026-12-10.
MARKET_ADJUST = True

# Gates use the date-clustered t (tree.stats t_day): gaps bunch on market-wide days
# (earnings season, macro shocks), and 1183+ scans already make chance "promising"
# nodes likely, so trades on one session count as one piece of evidence.
T_CLUSTER = True

# OPEN_PRINT_TOL = 3%: a first print further than this from the first minute's VWAP is a
# bad print (TER 2025-01-30 printed 102 then traded ~115; VRSK 2025-02-26 264 then ~288);
# real opening auctions sit within a percent or two of the first minute's average.
OPEN_PRINT_TOL = 0.03

# Option flow (options.py). Alpaca's option history starts in February 2024; earlier
# events get no flow file and NaN features rather than a fake zero.
OPTIONS_START = date(2024, 2, 1)
# Contracts expiring within 30 days and strikes within 15% of the prior close: where a
# gap day's speculative call/put flow concentrates, without listing whole chains.
OPTION_EXP_DAYS = 30
OPTION_STRIKE_BAND = 0.15
# Option bar requests take up to 100 symbols each.
OPTION_SYMBOLS_PER_REQUEST = 100
# Events whose flow is fetched per run: ~6-10 requests each, ~30 min per 500 (2026-12-12).
# 500 left an 11k backlog = 22 nights; 3000 lets the time cap below be the real limit.
OPTION_FLOW_BUDGET = 3000
# A hard cap on the option step: the job stops at 300 minutes and a cancelled job loses its
# commit. Run 49041371907 took 109 min end to end with a 500-event option step (~30 of it),
# so ~80 min for everything else + 120 here leaves ~100 min of margin. Unfetched events wait.
OPTION_FLOW_MAX_MINUTES = 120

# RULES: name of the current scoring rules (SPY-adjusted returns, t_day gates, ex-crash
# gate). When it changes, discovery re-grades nodes already past discovery, so the
# watchlist never promotes an idea that only passed under older, looser rules.
RULES = "2026-12-11 xret+t_day+ex_crash"

# CRASH: the 2025 tariff sell-off and rebound. A discovery node must also pass MIN_N,
# T_MIN and a positive mean without these weeks (tree.ex_crash_ok; Noah 2026-12-11):
# on 2026-12-11 most top slices came from them. split prints the same numbers.
CRASH = (date(2025, 3, 1), date(2025, 4, 30))

# MIN_N = 30 trades in discovery. Below this, a mean is mostly noise.
MIN_N = 30
# T_MIN = 2.0: one-sided ~2.3% false-positive rate PER TEST. With hundreds of
# nodes tested, several false "promising" nodes are expected; that is what the
# validation and holdout windows are for. The tree report prints how many nodes
# have been tested so the expected false count is visible.
T_MIN = 2.0
# Validation is a smaller window, so the bar is: same sign, positive net mean,
# t >= 1.0, n >= 15. It confirms direction, it does not re-prove significance.
VAL_MIN_N = 15
VAL_T_MIN = 1.0

# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
# SIP = consolidated volume (all exchanges). IEX alone is ~2-3% of volume and
# would distort every volume feature. Alpaca serves historical SIP on free
# accounts for data older than 15 minutes. The client stops on a 403 rather than
# mixing in IEX (run 1 showed mixed feeds put catalyst-day relvol at ~35x).
FEED = os.environ.get("RD_FEED", "sip")

# Universe (Noah 2026-12-13: "any liquid stocks", not only today's S&P 500).
# LIQ_MIN_DOLLAR_VOL = $20M a day: below it a name's options are thin (wide spreads eat a
# swing) and a 3% gap is often spread plus noise; the smallest S&P 500 names trade
# ~$30-50M a day, so they all pass. Screened twice: a symbol enters the universe if any
# month since WARMUP_START averaged this much (delisted names included: survivorship),
# and an event counts only if the 20 sessions BEFORE it averaged this much.
LIQ_MIN_DOLLAR_VOL = 20e6
# PRICE_MIN = $5: under it ticks are large vs price, many names are not optionable, and
# exchanges / brokers treat them as penny stocks. Checked on the prior close as it traded
# (unadjusted for later splits: RSLS was under $1 before a 1-for-25 reverse split).
PRICE_MIN = 5.0
# The asset list changes slowly (listings, delistings): refetch about monthly.
UNIVERSE_REFRESH_DAYS = 28
# Listing venues; OTC names are excluded (no reliable SIP coverage, rarely optionable).
UNIVERSE_EXCHANGES = ("NYSE", "NASDAQ", "ARCA", "AMEX", "BATS")

# Minute-bar fetch budget per build run. ~1 request per event at <=200 req/min
# means 6000 events ~ 30-60 min of a GitHub Actions run. Backfill completes over
# several nightly runs; each run reports attempted / succeeded / skipped.
MAX_EVENTS_PER_RUN = int(os.environ.get("RD_MAX_EVENTS", "6000"))


def rd_home() -> Path:
    """Cache directory for raw bars, news and the full feature table.

    Never committed. In CI it is restored/saved with actions/cache.
    """
    p = Path(os.environ.get("RD_HOME", str(Path.home() / ".research_desk")))
    p.mkdir(parents=True, exist_ok=True)
    return p


# Committed outputs
TREE_FILE = PKG_DIR / "tree" / "nodes.json"
# Stage 1 (bias.py): daily-bar bias nodes, judged by the same gates as TREE_FILE.
SCALP_TREE_FILE = PKG_DIR / "tree" / "scalp_nodes.json"
SCALP_DISCOVERY = PKG_DIR / "data" / "scalp_discovery.csv.gz"
SCALP_ALL = "scalp_all.csv.gz"  # in rd_home(): every window, never committed
# Scalp universe (Noah 2026-12-17, "any time" scalps): index ETFs plus the most traded
# single names, fixed so the table is the same population every session. One-cent spreads
# on $100+ prices keep the round trip near SCALP_COST_BPS.
SCALP_SYMBOLS = ("SPY", "QQQ", "IWM", "DIA", "AAPL", "MSFT", "NVDA", "AMZN", "META", "GOOGL",
                 "TSLA", "AMD", "AVGO", "NFLX", "JPM", "XOM", "LLY", "UNH", "COST", "MU",
                 "BAC", "WMT", "ORCL", "CRM", "COIN", "PLTR", "BA", "V", "MA", "HD",
                 # futures proxies (Noah 2026-12-17: "focused on futures"): Alpaca has no
                 # futures data, so research runs on the ETF that tracks each contract and QC
                 # confirms on the contract itself. SPY/QQQ/IWM/DIA above = ES/NQ/RTY/YM;
                 # GLD = GC, SLV = SI, USO = CL, UNG = NG, TLT = ZB.
                 "GLD", "SLV", "USO", "UNG", "TLT",
                 # sector ETFs (2026-12-18): the desks' sector lead-lag and laggard catch-up ideas
                 # need sector moves at the minute level; SMH for semis, the largest tech driver.
                 "XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC", "SMH")
# FUTURES_COST_BPS: round-trip cost of the mapped contract in bps of notional, as of
# 2026-12 (swing/macro desk spec): one tick / price + ~$2.50 fees / contract notional, at
# typical 2024-26 prices. ES 0.25/6000 + 2.5/300k; NQ 0.25/21000 + 2.5/420k; RTY 0.1/2300 +
# 2.5/115k; YM 1/44000 + 2.5/220k; GC 0.1/2600 + 2.5/260k; SI 0.005/30 + 2.5/150k;
# CL 0.01/70 + 2.5/70k; NG 0.001/3 + 2.5/30k; ZB (1/32)/115 + 2.5/115k. Rounded up.
FUTURES_COST_BPS = {"SPY": 0.5, "QQQ": 0.2, "IWM": 0.7, "DIA": 0.4, "GLD": 0.5, "SLV": 1.9,
                    "USO": 1.8, "UNG": 4.2, "TLT": 2.9}
# MICRO_COST_BPS: round trip of the MICRO contract in bps of notional (2026-12-19, intraday desk;
# a $2k account trades micros, not full-size). One tick / price + round-trip fees / notional,
# rounded up to 0.1 bp. MICRO_SPECS = (tick in index points, typical 2024-26 price, $ per point,
# $ round-trip fees ~ $0.62/side exchange + clearing + broker). Notional MES $5x6000 = $30k,
# MNQ $2x21000 = $42k, M2K $5x2300 = $11.5k, MYM $0.5x44000 = $22k. Same tick fraction as the
# full-size contract, ~same dollar fee on 1/10 the notional, so 1.6-2.5x FUTURES_COST_BPS.
# Excludes slippage beyond one tick and ETF-proxy basis. Use wherever micros are the vehicle.
MICRO_SPECS = {"SPY": (0.25, 6000, 5.0, 1.24), "QQQ": (0.25, 21000, 2.0, 1.24),
               "IWM": (0.1, 2300, 5.0, 1.24), "DIA": (1.0, 44000, 0.5, 1.24)}
MICRO_COST_BPS = {"SPY": 0.9, "QQQ": 0.5, "IWM": 1.6, "DIA": 0.8}
# FUTURES_EVENT_COST_BPS: round trip in bps of notional for the non-equity event screen (2026-12-19,
# intraday desk; head of desk: "real micro / full contract tick + fees", same form as MICRO_COST_BPS).
# FUTURES_EVENT_SPECS = (tick in price points, typical 2024-26 price, contract multiplier, $ round-trip
# fees): ZN 1/64 x $1000 at 110 = $110k; CL 0.01 x 1000 bbl at $72; MCL 100 bbl; GC 0.1 x 100 oz at
# $2600; MGC 10 oz; 6E 0.00005 x EUR125k at 1.08; M6E 0.0001 x EUR12.5k; NG 0.001 x 10,000 mmBtu at
# $3. Full-size fees ~$2.50, micro ~$1.24 per round trip. One tick of spread crossed per round trip;
# slippage beyond one tick not included. Use the micro where the vehicle is the micro.
FUTURES_EVENT_SPECS = {"ZN": (0.015625, 110, 1000, 2.5), "CL": (0.01, 72, 1000, 2.5),
                       "MCL": (0.01, 72, 100, 1.24), "GC": (0.1, 2600, 100, 2.5),
                       "MGC": (0.1, 2600, 10, 1.24), "6E": (0.00005, 1.08, 125000, 2.5),
                       "M6E": (0.0001, 1.08, 12500, 1.24), "NG": (0.001, 3.0, 10000, 2.5)}
FUTURES_EVENT_COST_BPS = {"ZN": 1.7, "CL": 1.8, "MCL": 3.2, "GC": 0.5, "MGC": 0.9, "6E": 0.7,
                          "M6E": 1.9, "NG": 4.2}
PROXY_TREE_FILE = PKG_DIR / "tree" / "proxy_nodes.json"
# ---- Penny-stock stage (penny.py), Noah 2026-12-17
# $1 floor: under it many names are near delisting (Nasdaq's $1 bid rule) and sub-penny
# ticks; $5 cap: where the main desk starts (PRICE_MIN).
PENNY_PRICE_MIN, PENNY_PRICE_MAX = 1.0, 5.0
# $2M a day: a $10-20k position is under 1% of a day's dollar volume.
PENNY_MIN_DOLLAR_VOL = 2e6
# 10% gap: these names' daily range is ~8-10%, so a 10% gap is about one ATR, the same
# footing as a 3% gap on a large cap with a 2-3% range.
PENNY_GAP_MIN = 0.10
# 10 bps slippage on top of the estimated spread: marketable orders in thin books move
# the price beyond the quoted spread.
PENNY_SLIP_BPS = 10.0
# Spread used when the estimate is missing (new listing): 1%, typical for $1-$5 names.
PENNY_SPREAD_FALLBACK = 0.01
PENNY_TREE_FILE = PKG_DIR / "tree" / "penny_nodes.json"
PENNY_DISCOVERY = PKG_DIR / "data" / "penny_discovery.csv.gz"
PENNY_ALL = "penny_all.csv.gz"

# Discount-levels stage (levels.py): S&P 500 names only. The whole liquid universe would be
# ~1M filled limits a year, too big to commit; the S&P names are the ones with tight
# spreads and liquid options, which is where Noah would place these orders.
# FINRA short interest (event desk, ev_shortint.csv.gz): as-of feature, not an event. Each row is
# stamped when FINRA publishes it (8 business days after settlement), so a join on that time
# uses only what was public before the open.
SHORTINT_FILE = PKG_DIR / "catalysts" / "ev_shortint.csv.gz"
# Events stage (catalyst_stage.py): SEC-filing catalysts from the event desk's flag tables
EVENTS_TREE_FILE = PKG_DIR / "tree" / "events_nodes.json"
EVENTS_DISCOVERY = PKG_DIR / "data" / "events_discovery.csv.gz"
EVENTS_ALL = "events_all.csv.gz"
LEVELS_TREE_FILE = PKG_DIR / "tree" / "levels_nodes.json"
LEVELS_DISCOVERY = PKG_DIR / "data" / "levels_discovery.csv.gz"
LEVELS_ALL = "levels_all.csv.gz"
PROXY_DISCOVERY = PKG_DIR / "data" / "daily_proxy_discovery.csv.gz"
# Every-day stage (everyday.py, swing desk 2026-12-18): one row per liquid S&P 500 name per
# session, for families that are not gap days (sector laggards, volume shocks).
EVERY_TREE_FILE = PKG_DIR / "tree" / "every_nodes.json"
EVERY_DISCOVERY = PKG_DIR / "data" / "every_discovery.csv.gz"
EVERY_ALL = "every_all.csv.gz"
# secmeta.py: SIC sector and point-in-time shares outstanding, committed so tables rebuilt
# without the EDGAR cache keep them (small: one row per symbol / per filing).
SECTOR_FILE = PKG_DIR / "catalysts" / "sec_sector.csv"
SHARES_FILE = PKG_DIR / "catalysts" / "sec_shares.csv"
PROXY_ALL = "daily_proxy_all.csv.gz"
# Index of each futures proxy's contract, for the QC step.
FUTURES_PROXY = {"SPY": "ES", "QQQ": "NQ", "IWM": "RTY", "DIA": "YM", "GLD": "GC", "SLV": "SI",
                 "USO": "CL", "UNG": "NG", "TLT": "ZB"}
# SCALP_COST_BPS = 3 per round trip: ~0.5-2 bps of spread on these names at a 1-cent tick,
# plus ~1 bp of slippage on marketable orders; commission-free. 10 bps (COST_BPS) is the
# small/mid-cap gap figure and would erase any 15-minute edge on SPY by itself.
SCALP_COST_BPS = 3.0
# Symbol-months of 1-minute bars fetched per run (~30 names x 37 months in all): two runs fill it.
SCALP_MONTH_BUDGET = 600
BIAS_TREE_FILE = PKG_DIR / "tree" / "bias_nodes.json"
# Non-gap control (build.control_events): same names, quiet days, discovery window only.
DAILY_CONTROL = PKG_DIR / "data" / "daily_control_discovery.csv.gz"
DAILY_DISCOVERY = PKG_DIR / "data" / "daily_discovery.csv.gz"
DAILY_ALL = "daily_all.csv.gz"  # in rd_home(): every window, never committed
DISCOVERY_FEATURES = PKG_DIR / "data" / "features_discovery.csv.gz"
REPORTS_DIR = PKG_DIR / "reports"
# RSI(2) futures paper forward test: committed, the repo is its record (research_desk/forward.py).
FORWARD_DIR = Path(os.environ.get("RD_FORWARD_DIR", str(PKG_DIR / "forward")))
# Catalysts the research loop checked on the web (symbol, date, web_cat, source).
# Only news published before the event session's open may be tagged.
WEB_TAGS_FILE = PKG_DIR / "catalysts" / "web_tags.csv"
# earnings.py: earn_8k per (symbol, date) from SEC 8-K Item 2.02 acceptance times.
EARNINGS_FILE = PKG_DIR / "catalysts" / "earnings_8k.csv"
# EDGAR is fetched only where RD_EDGAR=1 (the research_desk workflow), so tests and local
# runs never touch the network for it.
EDGAR_ON = os.environ.get("RD_EDGAR") == "1"
