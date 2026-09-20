"""Symbol universe for nightly scans.

V2-011a: Widen to panel_free_v1 (S&P 500 constituents) with tradability filters.
Universe = the panel_free_v1 ticker list (501 symbols from stock_screener validation).
Filters: Alpaca tradable + fractionable + price floor + volume floor.
"""
from __future__ import annotations

import json
from typing import List, Dict
from pathlib import Path

from atlas.execute.broker import Broker


# Panel_free_v1 ticker list (501 symbols)
# Source: ~/stock_screener/panel_free_v1/manifest.json (created 2026-07-19)
# Provenance: Current S&P 500 constituents (Wikipedia) with max yfinance history
#
# SURVIVORSHIP BIAS: This panel contains only current S&P 500 members - survivors by
# definition. Companies that were in the index but were delisted (bankruptcies,
# acquisitions, fallen angels) are absent. Backtest results on this panel are upper
# bounds on true strategy performance.
#
# STRATEGY VALIDATION: willr_oversold's 99.65% entry-set agreement was measured on
# THIS panel (current S&P 500 with max history), not on a time-varying panel from
# 1962-2025. The agreement number carries over because we're scanning the same universe.
#
# Note: BF.B and BRK.B use dots (Alpaca format) not hyphens (stock_screener format).
# This is 501 symbols, not 503 - earlier version had duplicates from format mismatch.
PANEL_FREE_V1_TICKERS = ["A","AAPL","ABBV","ABNB","ABT","ACGL","ACN","ADBE","ADI","ADM","ADP","ADSK","AEE","AEP","AES","AFL","AIG","AIZ","AJG","AKAM","ALB","ALGN","ALL","ALLE","AMAT","AMCR","AMD","AME","AMGN","AMP","AMT","AMZN","ANET","AON","AOS","APA","APD","APH","APO","APP","APTV","ARE","ARES","ATO","AVB","AVGO","AVY","AWK","AXON","AXP","AZO","BA","BAC","BALL","BAX","BBY","BDX","BEN","BF.B","BG","BIIB","BKNG","BKR","BLDR","BLK","BMY","BNY","BR","BRK.B","BRO","BSX","BX","BXP","C","CAH","CARR","CASY","CAT","CB","CBOE","CBRE","CCI","CCL","CDNS","CDW","CEG","CF","CFG","CHD","CHRW","CHTR","CI","CIEN","CINF","CL","CLX","CMCSA","CME","CMG","CMI","CMS","CNC","CNP","COF","COHR","COIN","COO","COP","COR","COST","CPAY","CPRT","CPT","CRH","CRL","CRM","CRWD","CSCO","CSGP","CSX","CTAS","CTSH","CTVA","CVNA","CVS","CVX","D","DAL","DASH","DD","DDOG","DE","DECK","DELL","DG","DGX","DHI","DHR","DIS","DLR","DLTR","DOC","DOV","DOW","DPZ","DRI","DTE","DUK","DVA","DVN","DXCM","EA","EBAY","ECHO","ECL","ED","EFX","EG","EIX","EL","ELV","EME","EMR","EOG","EQIX","EQR","EQT","ERIE","ES","ESS","ETN","ETR","EVRG","EW","EXC","EXE","EXPD","EXPE","EXR","F","FANG","FAST","FCX","FDS","FDX","FE","FFIV","FICO","FIS","FISV","FITB","FIX","FLEX","FOX","FOXA","FRT","FSLR","FTNT","FTV","GD","GDDY","GE","GEHC","GEN","GEV","GILD","GIS","GL","GLW","GM","GNRC","GOOG","GOOGL","GPC","GPN","GRMN","GS","GWW","HAL","HAS","HBAN","HCA","HD","HIG","HII","HLT","HON","HOOD","HPE","HPQ","HRL","HSIC","HST","HSY","HUBB","HUM","HWM","IBKR","IBM","ICE","IDXX","IEX","IFF","INCY","INTC","INTU","INVH","IP","IQV","IR","IRM","ISRG","IT","ITW","IVZ","J","JBHT","JBL","JCI","JKHY","JNJ","JPM","KDP","KEY","KEYS","KHC","KIM","KKR","KLAC","KMB","KMI","KO","KR","KVUE","L","LDOS","LEN","LH","LHX","LII","LIN","LITE","LLY","LMT","LNT","LOW","LRCX","LULU","LUV","LVS","LYB","LYV","MA","MAA","MAR","MAS","MCD","MCHP","MCK","MCO","MDLZ","MDT","MET","META","MGM","MKC","MLM","MMM","MNST","MO","MOS","MPC","MPWR","MRK","MRNA","MRSH","MRVL","MS","MSCI","MSFT","MSI","MTB","MTD","MU","NCLH","NDAQ","NDSN","NEE","NEM","NFLX","NI","NKE","NOC","NOW","NRG","NSC","NTAP","NTRS","NUE","NVDA","NVR","NWS","NWSA","NXPI","O","ODFL","OKE","OMC","ON","ORCL","ORLY","OTIS","OXY","PANW","PAYX","PCAR","PCG","PEG","PEP","PFE","PFG","PG","PGR","PH","PHM","PKG","PLD","PLTR","PM","PNC","PNR","PNW","PODD","PPG","PPL","PRU","PSA","PSKY","PSX","PTC","PWR","PYPL","Q","QCOM","RCL","REG","REGN","RF","RJF","RL","RMD","ROK","ROL","ROP","ROST","RSG","RTX","RVTY","SBAC","SBUX","SCHW","SHW","SJM","SLB","SMCI","SNA","SNDK","SNPS","SO","SOLV","SPG","SPGI","SRE","STE","STLD","STT","STX","STZ","SW","SWK","SWKS","SYF","SYK","SYY","T","TAP","TDG","TDY","TECH","TEL","TER","TFC","TGT","TJX","TKO","TMO","TMUS","TPL","TPR","TRGP","TRMB","TROW","TRV","TSCO","TSLA","TSN","TT","TTD","TTWO","TXN","TXT","TYL","UAL","UBER","UDR","UHS","ULTA","UNH","UNP","UPS","URI","USB","V","VEEV","VICI","VLO","VLTO","VMC","VRSK","VRSN","VRT","VRTX","VST","VTR","VTRS","VZ","WAB","WAT","WBD","WDAY","WDC","WEC","WELL","WFC","WM","WMB","WMT","WRB","WSM","WST","WTW","WY","WYNN","XEL","XOM","XYL","XYZ","YUM","ZBH","ZBRA","ZTS"]  # fmt: skip


# V2-011a: Price and volume floors to filter out illiquid / penny stocks
#
# Price floor: $5.00
#   Reasoning: Below $5 SEC classifies as "low-priced security" with higher spreads.
#   Filters out distressed/micro-caps where mean-reversion signals are less reliable.
#   At $2000 account, $5 floor allows 400 shares max position, reasonable granularity.
#   Status on panel_free_v1: NON-BINDING (min observed: $13.89 - F, all 501 symbols pass)
MIN_PRICE = 5.00

# Volume floor: $1M daily notional (price * volume)
#   Reasoning: $1M/day ≈ $250K/hour ≈ enough liquidity to exit a ~$400 position (5-position portfolio)
#   without material slippage. Lower volume means fills move the market, invalidating entry assumptions.
#   SPY trades $30B/day, this targets mid-tier liquidity (e.g., $50 stock with 20K shares/day).
#   Status on panel_free_v1: PARTIALLY BINDING (rejects ~7/501 symbols: ERIE, ALGN, SJM, GL, AIZ, FOX, ESS)
#   Min observed: $530K - ERIE
MIN_DAILY_NOTIONAL = 1_000_000.0

# Rule 5 (what it admits, what it rejects):
# Admits:  Mid-to-large cap S&P 500 constituents with deep liquidity
# Rejects: Penny stocks (<$5), illiquid names (<$1M/day), delisted symbols
# Purpose: Guard against expanding universe to small-caps or distressed names where
#          mean-reversion signals are less reliable and slippage is high
# Consequence: On panel_free_v1 (current S&P 500), price floor is inert, volume floor
#              rejects ~1.4% of symbols. On a wider universe (e.g., Russell 2000),
#              these floors would filter ~40-60% of names.


def get_universe(broker: Broker | None = None) -> tuple[List[str], Dict[str, int]]:
    """Return the list of symbols to scan nightly plus filter step counts.

    V2-011a: Loads panel_free_v1 (S&P 500 constituents), filters to Alpaca tradable/fractionable,
    applies price and volume floors. Reports counts at each step.

    V2-018 Part 2: Separate fetch_failed from below_floor (Rule 6: data outage must never
    be reportable as filter rejection).

    Args:
        broker: Optional broker for tradability check. If None, returns full panel.

    Returns:
        Tuple of (filtered_symbols, filter_counts) where filter_counts is a dict:
        {
            "panel": N,
            "tradable_and_fractionable": N,
            "snapshot_fetch_failed": N,  # Symbols that failed to fetch (HTTP 404, etc.)
            "below_floors": N,           # Symbols that fetched but failed price/volume floors
            "above_floors": N            # Symbols that passed all filters
        }
    """
    counts = {}
    counts["panel"] = len(PANEL_FREE_V1_TICKERS)
    print(f"[universe] panel_free_v1: {counts['panel']} symbols")

    if broker is None:
        # No broker available - return full panel (e.g., for tests)
        counts["tradable_and_fractionable"] = counts["panel"]
        counts["snapshot_fetch_failed"] = 0
        counts["below_floors"] = 0
        counts["above_floors"] = counts["panel"]
        return PANEL_FREE_V1_TICKERS, counts

    # Filter 1+2: Alpaca tradable AND fractionable (batched in one API call)
    # V2-011a: GET /v2/assets?status=active returns all assets with both flags
    # Unbatched: 1 + 500 calls (~150s), Batched: 1 call (<1s)
    # V2-020: Catch asset filter failure and record it
    try:
        valid = _filter_tradable_and_fractionable(broker, PANEL_FREE_V1_TICKERS)
    except Exception as e:
        # Asset filter failed - record error and return empty universe
        counts["tradable_and_fractionable"] = 0
        counts["snapshot_fetch_failed"] = 0
        counts["below_floors"] = 0
        counts["above_floors"] = 0
        counts["asset_filter_failed"] = str(e)
        print(f"[universe] ERROR: asset filter failed - {e}")
        return [], counts

    counts["tradable_and_fractionable"] = len(valid)
    print(f"[universe] tradable+fractionable: {counts['tradable_and_fractionable']} symbols")

    # Filter 3: Price and volume floors
    # Get latest quotes and filter by price >= $5 and daily_notional >= $1M
    # Note: On current S&P 500, price floor is non-binding (min $13.89)
    # Volume floor rejects ~7 symbols (ERIE, ALGN, SJM, GL, AIZ, FOX, ESS)
    # V2-018 Part 2: Track fetch failures separately from floor rejections
    filtered, fetch_failed_count, below_floor_count = _filter_liquidity(broker, valid)
    counts["snapshot_fetch_failed"] = fetch_failed_count
    counts["below_floors"] = below_floor_count
    counts["above_floors"] = len(filtered)
    print(f"[universe] snapshot_fetch_failed: {fetch_failed_count}, below_floors: {below_floor_count}, above_floors: {counts['above_floors']}")

    return filtered, counts


def _filter_tradable_and_fractionable(broker: Broker, symbols: List[str]) -> List[str]:
    """Filter to Alpaca tradable and fractionable symbols in one bulk API call.

    V2-011a batching: GET /v2/assets?status=active returns all assets in one call.
    Extract tradable and fractionable flags from the response, avoiding 500+ per-symbol calls.

    Unbatched: 1 + 500 calls (tradable bulk + fractionable per-symbol) = ~150s at 200 req/min
    Batched: 1 call = <1s

    Returns:
        Symbols that are both tradable AND fractionable
    """
    # For FakeBroker (tests), skip API call and return all
    if not hasattr(broker, "_request"):
        return symbols

    try:
        # Fetch all active assets from Alpaca in one call
        # GET /v2/assets?status=active returns full asset list with all flags
        assets = broker._request("GET", "/v2/assets", params={"status": "active"})

        # Build set of symbols that are both tradable and fractionable
        valid_symbols = {
            a["symbol"]
            for a in assets
            if a.get("tradable", False) and a.get("fractionable", False)
        }

        # Filter panel to valid subset
        return [s for s in symbols if s in valid_symbols]

    except Exception as e:
        # V2-020: Asset filter failure is a failed run, not a wider universe.
        # On API error, raise instead of returning unfiltered panel.
        # A filter that cannot run is a failed run, not degraded mode.
        # This will be caught in get_universe() and recorded as asset_filter_failed.
        raise Exception(f"asset_filter_failed: {e}") from e


def _filter_liquidity(broker: Broker, symbols: List[str]) -> tuple[List[str], int, int]:
    """Filter by price and volume floors using batched snapshot requests.

    Price floor: $5.00 (removes penny stocks / distressed names)
    Volume floor: $1M daily notional (ensures sufficient liquidity to exit positions)

    V2-011a batching: Alpaca's snapshots endpoint accepts comma-separated symbols.
    Unbatched: 500 calls (~150s at 200 req/min), Batched: 5 calls (<2s)

    V2-018 Part 2 (Rule 6): Separate fetch_failed from below_floor.
    Data outage must never be reportable as filter rejection.

    Returns:
        Tuple of (filtered_symbols, fetch_failed_count, below_floor_count)
        - filtered_symbols: Symbols that passed price and volume floors
        - fetch_failed_count: Symbols where snapshot API call failed (HTTP 404, etc.)
        - below_floor_count: Symbols that fetched successfully but failed floors
    """
    # For FakeBroker (tests), skip API call and return all
    if not hasattr(broker, "_request"):
        return symbols, 0, 0

    try:
        filtered = []
        fetch_failed_count = 0
        below_floor_count = 0
        batch_size = 100  # Alpaca snapshots endpoint limit per request

        # Process symbols in batches
        for i in range(0, len(symbols), batch_size):
            batch = symbols[i:i + batch_size]
            symbols_param = ",".join(batch)

            try:
                # GET /v2/stocks/snapshots?symbols=AAPL,MSFT,...
                # V2-018 Part 3: Use _data_request() for market data endpoints (data.alpaca.markets)
                response = broker._data_request("GET", "/v2/stocks/snapshots", params={"symbols": symbols_param})

                # Response format: {"AAPL": {...}, "MSFT": {...}, ...}
                for symbol in batch:
                    snapshot = response.get(symbol)
                    if not snapshot:
                        # Symbol in batch but not in response - fetch failed for this specific symbol
                        fetch_failed_count += 1
                        continue

                    # Extract price and volume from snapshot
                    latest_trade = snapshot.get("latestTrade", {})
                    daily_bar = snapshot.get("dailyBar", {})

                    price = latest_trade.get("p") or daily_bar.get("c")  # Last trade price or daily close
                    volume = daily_bar.get("v", 0)  # Daily volume

                    if price is None:
                        # Fetched but missing price data - count as fetch failure
                        fetch_failed_count += 1
                        continue

                    # Check floors
                    if price < MIN_PRICE:
                        below_floor_count += 1
                        continue

                    daily_notional = price * volume
                    if daily_notional < MIN_DAILY_NOTIONAL:
                        below_floor_count += 1
                        continue

                    filtered.append(symbol)

            except Exception as e:
                # Entire batch failed (HTTP 404, network error, etc.) - count all symbols as fetch_failed
                print(f"[universe] WARNING: snapshot batch {i//batch_size + 1} failed ({e})")
                fetch_failed_count += len(batch)
                continue

        return filtered, fetch_failed_count, below_floor_count

    except Exception as e:
        # Top-level failure - count all symbols as fetch_failed
        print(f"[universe] WARNING: liquidity filter failed ({e}), counting all as fetch_failed")
        return [], len(symbols), 0
