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
    key_id = os.getenv("ALPACA_API_KEY_ID")
    secret = os.getenv("ALPACA_API_SECRET_KEY")
    if not key_id or not secret:
        # Try loading from config
        try:
            config._load_alpaca_keys()
            key_id = os.getenv("ALPACA_API_KEY_ID")
            secret = os.getenv("ALPACA_API_SECRET_KEY")
        except config.ConfigError:
            pass

    if not key_id or not secret:
        raise config.ConfigError("Alpaca API keys not found")

    return {
        "APCA-API-KEY-ID": key_id,
        "APCA-API-SECRET-KEY": secret,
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
    - Otherwise fetch fresh data and update cache
    """
    cached = load_cached_bars(symbol)

    today = date.today()

    if cached is not None and not cached.empty:
        latest = cached.index[-1].date()
        # Cache is fresh if latest bar is today or yesterday
        # (yesterday is acceptable because market may not have closed yet today)
        if (today - latest).days <= 1:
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
