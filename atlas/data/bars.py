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

    BB-1: Added pagination handling. Alpaca's /v2/stocks/bars endpoint paginates
    at 10,000 bars. Without following next_page_token, symbols appearing in later
    pages are silently dropped.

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
        base_params = {
            "symbols": symbols_param,
            "start": start.isoformat(),
            "end": (end + timedelta(days=1)).isoformat(),  # Alpaca end is exclusive
            "timeframe": "1Day",
            "feed": "iex",
            "adjustment": "split",
        }

        # BB-1: Follow pagination to exhaustion
        bars_by_symbol: Dict[str, List] = {}
        page_token = None
        pages_fetched = 0

        try:
            while True:
                params = base_params.copy()
                if page_token:
                    params["page_token"] = page_token

                resp = requests.get(url, headers=_data_api_headers(), params=params, timeout=30)

                if resp.status_code == 429:
                    # Rate limit - track which symbols failed
                    failed_symbols.extend(batch)
                    print(f"[bars] 429 rate limit on batch {i//batch_size + 1} ({len(batch)} symbols)")
                    break

                if resp.status_code != 200:
                    raise RuntimeError(f"Alpaca data API error {resp.status_code}: {resp.text}")

                data = resp.json()
                pages_fetched += 1

                # Merge bars from this page
                page_bars = data.get("bars", {})
                for symbol, bars in page_bars.items():
                    if symbol not in bars_by_symbol:
                        bars_by_symbol[symbol] = []
                    bars_by_symbol[symbol].extend(bars)

                # Check for next page
                page_token = data.get("next_page_token")
                if not page_token:
                    break

            # BB-1: Log per chunk
            symbols_with_bars = len([s for s, bars in bars_by_symbol.items() if bars])
            symbols_empty = len(batch) - symbols_with_bars
            total_bars = sum(len(bars) for bars in bars_by_symbol.values())

            print(f"[bars] Batch {i//batch_size + 1}: {len(batch)} symbols, {pages_fetched} pages, "
                  f"{total_bars} bars, {symbols_empty} empty")
            if symbols_empty > 0:
                empty_symbols = [s for s in batch if s not in bars_by_symbol or not bars_by_symbol.get(s)]
                print(f"[bars]   Empty: {', '.join(empty_symbols[:10])}" +
                      (f" ... and {len(empty_symbols) - 10} more" if len(empty_symbols) > 10 else ""))

            # Parse bars into DataFrames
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

        # BB-1: Validate every fetched frame, retry failures individually
        failed_validation: List[tuple[str, str]] = []  # (symbol, reason)

        # Rule-5: Frame must have approximately the right number of bars
        # Lookback days ≈ business days × 1.4 (weekends) × 1.02 (holidays)
        # 365 days → expect ~251 business days (min 219 to allow for gaps)
        # 400 days → expect ~275 business days (min 240 to allow for gaps)
        min_bars = int(lookback_days * 0.6)  # ~60% of calendar days = business days with margin

        for symbol, df in fetched.items():
            # Validation: non-empty, last date is recent, sufficient bars
            if df.empty:
                failed_validation.append((symbol, "empty_frame"))
                continue

            last_date = df.index[-1].date()
            days_stale = (today - last_date).days

            # Rule-5: Last bar must be from today or yesterday (same as cache policy)
            # Admits: bars through yesterday when running pre-market today
            # Rejects: bars ending 2+ sessions early (data gap or stale response)
            if days_stale > 1:
                failed_validation.append((symbol, f"stale_last_date:{last_date}"))
                continue

            # Validate bar count
            if len(df) < min_bars:
                failed_validation.append((symbol, f"insufficient_bars:{len(df)}<{min_bars}"))
                continue

            # Validation passed - save to cache and add to results
            save_bars_to_cache(symbol, df)
            results[symbol] = df

        # BB-1: Retry failed symbols individually
        if failed_validation:
            retry_symbols = [sym for sym, reason in failed_validation]
            print(f"[bars] Retrying {len(retry_symbols)} symbols individually (validation failures)")

            for symbol in retry_symbols:
                try:
                    df = fetch_daily_bars(symbol, start, today)

                    # Same validation
                    if df.empty:
                        continue
                    if (today - df.index[-1].date()).days > 1:
                        continue
                    if len(df) < min_bars:
                        continue

                    # Retry succeeded
                    save_bars_to_cache(symbol, df)
                    results[symbol] = df
                    print(f"[bars]   {symbol}: retry succeeded")
                except Exception as e:
                    print(f"[bars]   {symbol}: retry failed ({e})")
                    continue

            # Report symbols that failed even after retry
            still_failed = set(retry_symbols) - set(results.keys())
            if still_failed:
                print(f"[bars] {len(still_failed)} symbols failed validation and retry: {', '.join(sorted(still_failed)[:10])}" +
                      (f" ... and {len(still_failed) - 10} more" if len(still_failed) > 10 else ""))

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
