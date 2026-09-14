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


# Panel_free_v1 ticker list (S&P 500 constituents as of 2026-07-19)
# Source: ~/stock_screener/panel_free_v1/manifest.json
# This is the universe willr_oversold's 99.65% entry-set agreement was measured on.
PANEL_FREE_V1_TICKERS = ["A","AAPL","ABBV","ABNB","ABT","ACGL","ACN","ADBE","ADI","ADM","ADP","ADSK","AEE","AEP","AES","AFL","AIG","AIZ","AJG","AKAM","ALB","ALGN","ALL","ALLE","AMAT","AMCR","AMD","AME","AMGN","AMP","AMT","AMZN","ANET","AON","AOS","APA","APD","APH","APTV","ARE","ATO","AVB","AVGO","AVY","AWK","AXON","AXP","AZO","BA","BAC","BALL","BAX","BBY","BDX","BEN","BF.B","BG","BIIB","BIO","BK","BKNG","BKR","BLDR","BLK","BMY","BR","BRK.B","BRO","BSX","BWA","BX","BXP","C","CAG","CAH","CARR","CAT","CB","CBOE","CBRE","CCI","CCL","CDNS","CDW","CE","CEG","CF","CFG","CHD","CHRW","CHTR","CI","CINF","CL","CLX","CMCSA","CME","CMG","CMI","CMS","CNC","CNP","COF","COO","COP","COR","COST","CPAY","CPB","CPRT","CPT","CRL","CRM","CSCO","CSGP","CSX","CTAS","CTLT","CTRA","CTSH","CTVA","CVS","CVX","CZR","D","DAL","DAY","DD","DE","DECK","DEI","DELL","DFS","DG","DGX","DHI","DHR","DIS","DLR","DLTR","DOC","DOV","DOW","DPZ","DRI","DTE","DUK","DVA","DVN","DXCM","EA","EBAY","ECL","ED","EFX","EG","EIX","EL","ELV","EMN","EMR","ENPH","EOG","EPAM","EQIX","EQR","EQT","ERIE","ES","ESS","ETN","ETR","ETSY","EVRG","EW","EXC","EXPD","EXPE","EXR","F","FANG","FAST","FCX","FDS","FDX","FE","FFIV","FI","FICO","FIS","FITB","FMC","FOX","FOXA","FRT","FSLR","FTNT","FTV","GD","GDDY","GE","GEHC","GEN","GEV","GILD","GIS","GL","GLW","GM","GNRC","GOOG","GOOGL","GPC","GPN","GRMN","GS","GWW","HAL","HAS","HBAN","HCA","HD","HES","HIG","HII","HLT","HOLX","HON","HPE","HPQ","HRL","HSIC","HST","HSY","HUBB","HUM","HWM","IBM","ICE","IDXX","IEX","IFF","ILMN","INCY","INTC","INTU","INVH","IP","IPG","IQV","IR","IRM","ISRG","IT","ITW","IVZ","J","JBHT","JBL","JCI","JKHY","JNJ","JNPR","JPM","K","KDP","KEY","KEYS","KHC","KIM","KLAC","KMB","KMI","KMX","KO","KR","KVUE","L","LDOS","LEN","LH","LHX","LIN","LKQ","LLY","LMT","LNT","LOW","LRCX","LULU","LUV","LVS","LW","LYB","LYV","MA","MAA","MAR","MAS","MCD","MCHP","MCK","MCO","MDLZ","MDT","MET","META","MGM","MHK","MKC","MKTX","MLM","MMC","MMM","MNST","MO","MOH","MOS","MPC","MPWR","MRK","MRNA","MRO","MS","MSCI","MSFT","MSI","MTB","MTCH","MTD","MU","NCLH","NDAQ","NDSN","NEE","NEM","NFLX","NI","NKE","NOC","NOW","NRG","NSC","NTAP","NTRS","NUE","NVDA","NVR","NWS","NWSA","NXPI","O","ODFL","OKE","OMC","ON","ORCL","ORLY","OTIS","OXY","PANW","PARA","PAYC","PAYX","PCAR","PCG","PEG","PEP","PFE","PFG","PG","PGR","PH","PHM","PKG","PLD","PM","PNC","PNR","PNW","PODD","POOL","PPG","PPL","PRU","PSA","PSX","PTC","PWR","PYPL","QCOM","QRVO","RCL","REG","REGN","RF","RJF","RL","RMD","ROK","ROL","ROP","ROST","RSG","RTX","RVTY","SBAC","SBUX","SCHW","SHW","SJM","SLB","SMCI","SNA","SNPS","SO","SOLV","SPG","SPGI","SRE","STE","STLD","STT","STX","STZ","SWK","SWKS","SYF","SYK","SYY","T","TAP","TDG","TDY","TECH","TEL","TER","TFC","TFX","TGT","THC","TJX","TMO","TMUS","TPR","TRGP","TRMB","TROW","TRV","TSCO","TSLA","TSN","TT","TTWO","TXN","TXT","TYL","UAL","UBER","UDR","UHS","ULTA","UNH","UNP","UPS","URI","USB","V","VICI","VLO","VLTO","VMC","VRSK","VRSN","VRTX","VST","VTR","VTRS","VZ","WAB","WAT","WBA","WBD","WDC","WEC","WELL","WFC","WM","WMB","WMT","WRB","WST","WTW","WY","WYNN","XEL","XOM","XYL","XYZ","YUM","ZBH","ZBRA","ZTS"]  # fmt: skip


# V2-011a: Price and volume floors to filter out illiquid / penny stocks
# Price floor: $5.00
#   Reasoning: Below $5 SEC classifies as "low-priced security" with higher spreads.
#   Filters out distressed/micro-caps where mean-reversion signals are less reliable.
#   At $2000 account, $5 floor allows 400 shares max position, reasonable granularity.
MIN_PRICE = 5.00

# Volume floor: $1M daily notional (price * volume)
#   Reasoning: $1M/day ≈ $250K/hour ≈ enough liquidity to exit a ~$400 position (5-position portfolio)
#   without material slippage. Lower volume means fills move the market, invalidating entry assumptions.
#   SPY trades $30B/day, this targets mid-tier liquidity (e.g., $50 stock with 20K shares/day).
MIN_DAILY_NOTIONAL = 1_000_000.0


def get_universe(broker: Broker | None = None) -> List[str]:
    """Return the list of symbols to scan nightly.

    V2-011a: Loads panel_free_v1 (S&P 500 constituents), filters to Alpaca tradable/fractionable,
    applies price and volume floors. Reports counts at each step.

    Args:
        broker: Optional broker for live tradability check. If None, returns full panel.

    Returns:
        Filtered list of tradable symbols meeting liquidity thresholds.
    """
    print(f"[universe] panel_free_v1: {len(PANEL_FREE_V1_TICKERS)} symbols")

    if broker is None:
        # No broker available - return full panel (e.g., for tests)
        return PANEL_FREE_V1_TICKERS

    # Filter 1: Alpaca tradable
    # Alpaca /v2/assets endpoint returns tradable=True for symbols available for trading
    tradable = _filter_tradable(broker, PANEL_FREE_V1_TICKERS)
    print(f"[universe] tradable: {len(tradable)} symbols")

    # Filter 2: Alpaca fractionable
    # Fractionable=True means we can buy fractional shares ($400 notional → exact allocation)
    # Non-fractionable requires whole shares, introducing sizing error on small accounts
    fractionable = _filter_fractionable(broker, tradable)
    print(f"[universe] fractionable: {len(fractionable)} symbols")

    # Filter 3: Price and volume floors
    # Get latest quotes and filter by price >= $5 and daily_notional >= $1M
    filtered = _filter_liquidity(broker, fractionable)
    print(f"[universe] above floors (price>=${MIN_PRICE}, notional>=${MIN_DAILY_NOTIONAL/1e6:.1f}M): {len(filtered)} symbols")

    return filtered


def _filter_tradable(broker: Broker, symbols: List[str]) -> List[str]:
    """Filter to Alpaca tradable symbols.

    Uses /v2/assets?status=active to check tradable flag.
    Removes delisted, halted, or otherwise untradable symbols.
    """
    # For FakeBroker (tests), skip API call and return all
    if not hasattr(broker, "_request"):
        return symbols

    try:
        # Fetch all active assets from Alpaca
        # GET /v2/assets?status=active returns all tradable symbols
        assets = broker._request("GET", "/v2/assets", params={"status": "active"})

        # Build set of tradable symbols
        tradable_set = {a["symbol"] for a in assets if a.get("tradable", False)}

        # Filter panel to tradable subset
        return [s for s in symbols if s in tradable_set]

    except Exception as e:
        # On API error, warn and return full panel (degraded mode)
        print(f"[universe] WARNING: tradable filter failed ({e}), using full panel")
        return symbols


def _filter_fractionable(broker: Broker, symbols: List[str]) -> List[str]:
    """Filter to Alpaca fractionable symbols.

    Uses /v2/assets endpoint to check fractionable flag.
    Non-fractionable symbols require whole-share purchases, which introduces sizing error.
    """
    # For FakeBroker (tests), skip API call and return all
    if not hasattr(broker, "_request"):
        return symbols

    try:
        # Fetch assets for each symbol and check fractionable flag
        # This is less efficient than tradable filter (per-symbol lookup)
        # but /v2/assets bulk endpoint doesn't support fractionable filtering
        fractionable_symbols = []
        for symbol in symbols:
            try:
                asset = broker._request("GET", f"/v2/assets/{symbol}")
                if asset.get("fractionable", False):
                    fractionable_symbols.append(symbol)
            except:
                # Symbol not found or not fractionable - skip it
                continue

        return fractionable_symbols

    except Exception as e:
        print(f"[universe] WARNING: fractionable filter failed ({e}), using tradable symbols")
        return symbols


def _filter_liquidity(broker: Broker, symbols: List[str]) -> List[str]:
    """Filter by price and volume floors.

    Price floor: $5.00 (removes penny stocks / distressed names)
    Volume floor: $1M daily notional (ensures sufficient liquidity to exit positions)

    Uses Alpaca latest trade + snapshot endpoints.
    """
    # For FakeBroker (tests), skip API call and return all
    if not hasattr(broker, "_request"):
        return symbols

    try:
        filtered = []
        for symbol in symbols:
            try:
                # Get latest snapshot (includes price and volume)
                # GET /v2/stocks/{symbol}/snapshot
                snapshot = broker._request("GET", f"/v2/stocks/{symbol}/snapshot")

                # Extract price and volume from latest bar/trade
                # Snapshot includes: latestTrade, latestQuote, dailyBar, prevDailyBar
                latest_trade = snapshot.get("latestTrade", {})
                daily_bar = snapshot.get("dailyBar", {})

                price = latest_trade.get("p") or daily_bar.get("c")  # Last trade price or daily close
                volume = daily_bar.get("v", 0)  # Daily volume

                if price is None:
                    # No price data available - skip
                    continue

                # Check floors
                if price < MIN_PRICE:
                    continue

                daily_notional = price * volume
                if daily_notional < MIN_DAILY_NOTIONAL:
                    continue

                filtered.append(symbol)

            except:
                # Symbol data unavailable - skip
                continue

        return filtered

    except Exception as e:
        print(f"[universe] WARNING: liquidity filter failed ({e}), using fractionable symbols")
        return symbols
