"""Daily bar data from Alpaca — cached at $ATLAS_HOME/bars/.

Alpaca data API: https://data.alpaca.markets (IEX feed on paper accounts).
Bars are facts; the cache is derived and rebuildable (rule 1).
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import requests

from atlas import config


def _data_api_url() -> str:
    """Alpaca data API base URL."""
    return "https://data.alpaca.markets"


def _data_api_headers() -> Dict[str, str]:
    """Headers for Alpaca data API (same keys as trading API)."""
    creds = config.load_credentials()
    return {
        "APCA-API-KEY-ID": creds.key_id,
        "APCA-API-SECRET-KEY": creds.secret,
    }


def _cache_dir() -> Path:
    """Bar cache directory: $ATLAS_HOME/bars/"""
    d = config.atlas_home() / "bars"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _cache_path(symbol: str) -> Path:
    """Cache file path for one symbol's daily bars."""
    return _cache_dir() / f"{symbol}.csv"


def fetch_daily_bars(symbol: str, start: date, end: date) -> pd.DataFrame:
    """Fetch daily bars from Alpaca data API.

    Args:
        symbol: Ticker symbol
        start: Start date (inclusive)
        end: End date (inclusive)

    Returns:
        DataFrame with columns: Date (index), Open, High, Low, Close, Volume

    Raises:
        RuntimeError: If API request fails
    """
    url = f"{_data_api_url()}/v2/stocks/{symbol}/bars"
    params = {
        "start": start.isoformat(),
        "end": (end + timedelta(days=1)).isoformat(),  # Alpaca end is exclusive
        "timeframe": "1Day",
        "feed": "iex",  # IEX feed for paper accounts
        "adjustment": "split",  # Split-adjusted only (no dividends)
    }

    resp = requests.get(url, headers=_data_api_headers(), params=params, timeout=10)

    if resp.status_code != 200:
        raise RuntimeError(f"Alpaca data API error {resp.status_code}: {resp.text}")

    data = resp.json()
    bars = data.get("bars", [])

    if not bars:
        # Return empty DataFrame with correct columns
        return pd.DataFrame(columns=["Date", "Open", "High", "Low", "Close", "Volume"]).set_index("Date")

    rows = []
    for b in bars:
        rows.append({
            "Date": b["t"][:10],  # "2026-09-09T00:00:00Z" → "2026-09-09"
            "Open": b["o"],
            "High": b["h"],
            "Low": b["l"],
            "Close": b["c"],
            "Volume": b["v"],
        })

    df = pd.DataFrame(rows)
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.set_index("Date").sort_index()
    return df


def fetch_daily_bars_batch(symbols: List[str], start: date, end: date, batch_size: int = 100) -> Dict[str, pd.DataFrame]:
    """Fetch daily bars for multiple symbols using Alpaca's multi-symbol endpoint.

    V2-011a: Batches requests to stay under Alpaca's 200 req/min rate limit.
    With 501 symbols, unbatched = 501 requests ≈ 3 minutes (exceeds timing budget).
    Batched at 100 symbols/request = 6 requests < 2 seconds.

    Args:
        symbols: List of ticker symbols
        start: Start date (inclusive)
        end: End date (inclusive)
        batch_size: Symbols per request (default 100, chosen to stay under 10K bars/response limit)

    Returns:
        Dict mapping symbol → DataFrame with columns: Date (index), Open, High, Low, Close, Volume
        Symbols that fail (429, 404, etc.) are omitted from the result.

    Raises:
        RuntimeError: If API request fails with non-recoverable error
    """
    results: Dict[str, pd.DataFrame] = {}
    failed_symbols: List[str] = []

    # Split symbols into batches
    for i in range(0, len(symbols), batch_size):
        batch = symbols[i:i + batch_size]
        symbols_param = ",".join(batch)

        url = f"{_data_api_url()}/v2/stocks/bars"
        params = {
            "symbols": symbols_param,
            "start": start.isoformat(),
            "end": (end + timedelta(days=1)).isoformat(),  # Alpaca end is exclusive
            "timeframe": "1Day",
            "feed": "iex",
            "adjustment": "split",
        }

        try:
            resp = requests.get(url, headers=_data_api_headers(), params=params, timeout=30)

            if resp.status_code == 429:
                # Rate limit - track which symbols failed
                failed_symbols.extend(batch)
                print(f"[bars] 429 rate limit on batch {i//batch_size + 1} ({len(batch)} symbols)")
                continue

            if resp.status_code != 200:
                raise RuntimeError(f"Alpaca data API error {resp.status_code}: {resp.text}")

            data = resp.json()
            bars_by_symbol = data.get("bars", {})

            # Parse response - bars are keyed by symbol
            for symbol in batch:
                bars = bars_by_symbol.get(symbol, [])
                if not bars:
                    # Symbol had no data - return empty DataFrame
                    results[symbol] = pd.DataFrame(columns=["Date", "Open", "High", "Low", "Close", "Volume"]).set_index("Date")
                    continue

                rows = []
                for b in bars:
                    rows.append({
                        "Date": b["t"][:10],  # "2026-09-09T00:00:00Z" → "2026-09-09"
                        "Open": b["o"],
                        "High": b["h"],
                        "Low": b["l"],
                        "Close": b["c"],
                        "Volume": b["v"],
                    })

                df = pd.DataFrame(rows)
                df["Date"] = pd.to_datetime(df["Date"])
                df = df.set_index("Date").sort_index()
                results[symbol] = df

        except Exception as e:
            print(f"[bars] Error fetching batch {i//batch_size + 1}: {e}")
            failed_symbols.extend(batch)
            continue

    if failed_symbols:
        print(f"[bars] Failed to fetch {len(failed_symbols)} symbols due to rate limit or errors")

    return results


def load_cached_bars(symbol: str) -> Optional[pd.DataFrame]:
    """Load daily bars from cache, if they exist."""
    p = _cache_path(symbol)
    if not p.exists():
        return None

    df = pd.read_csv(str(p), parse_dates=["Date"])
    df = df.set_index("Date").sort_index()
    return df


def save_bars_to_cache(symbol: str, df: pd.DataFrame) -> None:
    """Save daily bars to cache."""
    p = _cache_path(symbol)
    df_out = df.reset_index()
    df_out.to_csv(str(p), index=False)


def get_daily_bars(symbol: str, lookback_days: int = 365) -> pd.DataFrame:
    """Get daily bars for a symbol, using cache if fresh, else fetching.

    Args:
        symbol: Ticker symbol
        lookback_days: How many days of history to ensure (default 365)

    Returns:
        DataFrame with columns: Date (index), Open, High, Low, Close, Volume

    Cache policy:
    - If cache exists and latest bar is from today or yesterday, use it
    - Y-2: AND cache first bar is within tolerance of requested lookback
    - Otherwise fetch fresh data and update cache
    """
    cached = load_cached_bars(symbol)

    today = date.today()

    if cached is not None and not cached.empty:
        latest = cached.index[-1].date()
        # Cache is fresh if latest bar is today or yesterday
        # (yesterday is acceptable because market may not have closed yet today)
        if (today - latest).days <= 1:
            # Y-2: Also validate cache has approximately the right lookback range
            # When lookback_days changed (365→400 in V-1), reject old short caches
            first = cached.index[0].date()
            expected_start = today - timedelta(days=lookback_days)
            days_short = (first - expected_start).days

            # Rule-5: 30-day tolerance allows for weekends/holidays/delisting gaps
            # while rejecting caches from a different lookback setting.
            # 30 days = ~6 weeks = ~20-22 business days.
            # Admits: 365-day lookback (251 bars) when 365 requested (0 days short)
            # Admits: 400-day fetch with gaps (e.g., 370 days of actual data) when 400 requested
            # Rejects: 365-day lookback (251 bars, first ~2025-09-22) when 400 requested (~50 days short)
            # The V-1 case: 365→400 lookback created ~34 calendar days difference, rejected by this threshold
            if days_short <= 30:
                return cached

    # Fetch fresh data
    start = today - timedelta(days=lookback_days)
    df = fetch_daily_bars(symbol, start, today)

    if df.empty:
        # If fetch returned nothing, return cached data if available
        if cached is not None:
            return cached
        # Otherwise return empty
        return df

    # Save to cache
    save_bars_to_cache(symbol, df)
    return df


def get_daily_bars_batch(symbols: List[str], lookback_days: int = 365) -> Dict[str, pd.DataFrame]:
    """Get daily bars for multiple symbols, using cache where fresh, batching fetches.

    V2-011a: Optimized for nightly scans of ~500 symbols. Checks cache first,
    batches fetches for symbols needing fresh data.

    Args:
        symbols: List of ticker symbols
        lookback_days: How many days of history to ensure (default 365)

    Returns:
        Dict mapping symbol → DataFrame. Symbols that fail to fetch are omitted.
        The caller should track missing symbols as fetch failures.

    Cache policy (same as get_daily_bars):
    - If cache exists and latest bar is from today or yesterday, use it
    - Otherwise fetch fresh data and update cache
    """
    results: Dict[str, pd.DataFrame] = {}
    symbols_to_fetch: List[str] = []
    today = date.today()

    # Check cache for all symbols
    for symbol in symbols:
        cached = load_cached_bars(symbol)
        if cached is not None and not cached.empty:
            latest = cached.index[-1].date()
            if (today - latest).days <= 1:
                # Y-2: Also validate cache has approximately the right lookback range
                first = cached.index[0].date()
                expected_start = today - timedelta(days=lookback_days)
                days_short = (first - expected_start).days

                # Rule-5: 30-day tolerance (same as get_daily_bars)
                if days_short <= 30:
                    # Cache is fresh and has sufficient lookback
                    results[symbol] = cached
                    continue

        # Need to fetch this symbol
        symbols_to_fetch.append(symbol)

    # Batch fetch symbols that need fresh data
    if symbols_to_fetch:
        print(f"[bars] Fetching {len(symbols_to_fetch)} symbols (cached: {len(results)})")
        start = today - timedelta(days=lookback_days)
        fetched = fetch_daily_bars_batch(symbols_to_fetch, start, today)

        # Save fetched bars to cache and add to results
        for symbol, df in fetched.items():
            if not df.empty:
                save_bars_to_cache(symbol, df)
            results[symbol] = df

    return results


def clear_cache(symbol: Optional[str] = None) -> int:
    """Clear bar cache. If symbol is None, clears all symbols.

    Returns:
        Number of files removed
    """
    if symbol:
        p = _cache_path(symbol)
        if p.exists():
            p.unlink()
            return 1
        return 0
    else:
        count = 0
        for p in _cache_dir().glob("*.csv"):
            p.unlink()
            count += 1
        return count


def remove_most_recent_bar_from_cache(symbol: Optional[str] = None) -> int:
    """Remove only the most recent bar from cached files.

    V2-011a timing test: simulates the realistic condition at 09:25 AM where
    yesterday's bar didn't exist in the previous run. The cache has bars through
    T-2, and we need to fetch T-1 today.

    Args:
        symbol: If provided, only updates this symbol. Otherwise updates all cached symbols.

    Returns:
        Number of cache files modified
    """
    count = 0

    if symbol:
        paths = [_cache_path(symbol)] if _cache_path(symbol).exists() else []
    else:
        paths = list(_cache_dir().glob("*.csv"))

    for p in paths:
        try:
            df = pd.read_csv(str(p), parse_dates=["Date"])
            if len(df) > 1:
                # Remove last row (most recent bar)
                df = df.iloc[:-1]
                df.to_csv(str(p), index=False)
                count += 1
        except Exception as e:
            print(f"[bars] Error removing last bar from {p.name}: {e}")
            continue

    return count
