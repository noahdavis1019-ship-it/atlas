"""Read-only Alpaca market-data client for the research desk.

Data API (bars, news, option bars) plus read-only reference GETs on the paper
trading host: the option contract list and the asset list. No order or account endpoint is referenced.
Credentials come from atlas.config.load_credentials (env vars in CI, the 600 key
file locally) and are never printed: errors report status code and path only.
"""
from __future__ import annotations

import time
from datetime import datetime
from typing import Dict, Iterable, List, Optional

import pandas as pd
import requests

from research_desk import config

DATA_URL = "https://data.alpaca.markets"
# Contract lists live on the trading API. Atlas is paper-only, so the paper host.
REF_URL = "https://paper-api.alpaca.markets"
NY = "America/New_York"


class DataError(RuntimeError):
    pass


def _ts(x) -> pd.Timestamp:
    """Naive datetimes are New York time."""
    ts = pd.Timestamp(x)
    if ts.tzinfo is None:
        ts = ts.tz_localize(NY)
    return ts.tz_convert("UTC")


def _utc(x) -> str:
    """RFC3339 UTC string."""
    return _ts(x).strftime("%Y-%m-%dT%H:%M:%SZ")


def _headers() -> Dict[str, str]:
    from atlas.config import load_credentials

    c = load_credentials()
    return {"APCA-API-KEY-ID": c.key_id, "APCA-API-SECRET-KEY": c.secret}


class Client:
    def __init__(self, session: Optional[requests.Session] = None, feed: str = config.FEED):
        self.s = session or requests.Session()
        self.feed = feed
        self.requests = 0
        self._h: Optional[Dict[str, str]] = None

    def _get(self, path: str, params: dict, base: str = DATA_URL) -> dict:
        if self._h is None:
            self._h = _headers()
        last = "no attempt"
        for attempt in range(6):
            self.requests += 1
            try:
                r = self.s.get(base + path, params=params, headers=self._h, timeout=60)
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
                last = type(e).__name__
                # Retry: the host stopped answering for ~20 min on 2026-12-12 (run 49001240572).
                # Same backoff as 429/5xx (1,2,4,...s, cap 60s); then DataError like any exhaustion.
                time.sleep(min(2 ** attempt, 60))
                continue
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429 or r.status_code >= 500:
                # Retry: honour X-RateLimit-Reset when present, else exponential, cap 60s.
                last = f"HTTP {r.status_code}"
                reset = r.headers.get("X-RateLimit-Reset")
                wait = 2 ** attempt
                if reset:
                    try:
                        wait = max(1.0, float(reset) - time.time())
                    except ValueError:
                        pass
                time.sleep(min(wait, 60))
                continue
            raise DataError(f"HTTP {r.status_code} on {path}")
        raise DataError(f"retries exhausted on {path} (last: {last})")

    def _paged(self, path: str, params: dict, key: str, base: str = DATA_URL) -> List:
        out: List = []
        params = dict(params)
        while True:
            js = self._get(path, params, base)
            items = js.get(key) or []
            if isinstance(items, dict):  # multi-symbol bars: {sym: [bars]}
                for sym, rows in items.items():
                    for row in rows:
                        row["S"] = sym
                        out.append(row)
            else:
                out.extend(items)
            tok = js.get("next_page_token")
            if not tok:
                return out
            params["page_token"] = tok

    def spin_offs(self, symbols: Iterable[str], start: datetime, end: datetime) -> pd.DataFrame:
        """Spin-off ex-dates. Columns: symbol (parent), new_symbol (child), date (naive)."""
        params = {"symbols": ",".join(symbols), "types": "spin_off",
                  "start": pd.Timestamp(start).strftime("%Y-%m-%d"),
                  "end": pd.Timestamp(end).strftime("%Y-%m-%d"), "limit": 1000}
        rows = self._paged("/v1/corporate-actions", params, "corporate_actions")
        out = [{"symbol": r.get("source_symbol") or r.get("symbol"), "new_symbol": r.get("new_symbol"),
                "date": r.get("ex_date")} for r in rows if r.get("S") == "spin_offs"]
        df = pd.DataFrame(out, columns=["symbol", "new_symbol", "date"]).dropna(subset=["symbol", "date"])
        df["date"] = pd.to_datetime(df["date"])
        return df.drop_duplicates().reset_index(drop=True)

    def splits(self, symbols: Iterable[str], start: datetime, end: datetime) -> pd.DataFrame:
        """Forward and reverse split ex-dates. Columns: symbol, date (naive), ratio = new_rate /
        old_rate (shares after per share before: 10.0 for 10-for-1, 0.04 for 1-for-25).
        A split-adjusted price before the ex-date equals the raw price / ratio."""
        params = {"symbols": ",".join(symbols), "types": "forward_split,reverse_split",
                  "start": pd.Timestamp(start).strftime("%Y-%m-%d"),
                  "end": pd.Timestamp(end).strftime("%Y-%m-%d"), "limit": 1000}
        rows = self._paged("/v1/corporate-actions", params, "corporate_actions")
        out = []
        for r in rows:
            if r.get("S") not in ("forward_splits", "reverse_splits"):
                continue
            try:
                ratio = float(r["new_rate"]) / float(r["old_rate"])
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                continue
            out.append({"symbol": r.get("symbol"), "date": r.get("ex_date"), "ratio": ratio})
        df = pd.DataFrame(out, columns=["symbol", "date", "ratio"]).dropna(subset=["symbol", "date"])
        df["date"] = pd.to_datetime(df["date"])
        return df.drop_duplicates().reset_index(drop=True)

    def assets(self, status: str) -> pd.DataFrame:
        """US equity asset list (reference GET on the paper host). status: active | inactive
        (delisted). Columns: symbol, name, exchange, status."""
        rows = self._get("/v2/assets", {"status": status, "asset_class": "us_equity"}, base=REF_URL)
        return pd.DataFrame([{"symbol": r.get("symbol"), "name": r.get("name") or "",
                              "exchange": r.get("exchange"), "status": r.get("status")} for r in rows],
                            columns=["symbol", "name", "exchange", "status"])

    def option_contracts(self, underlying: str, exp_gte, exp_lte, strike_gte: float, strike_lte: float,
                         status: str) -> pd.DataFrame:
        """Contracts on one underlying. status 'inactive' lists expired ones (history).
        Columns: symbol, type (call/put), strike, expiration."""
        params = {"underlying_symbols": underlying, "status": status,
                  "expiration_date_gte": pd.Timestamp(exp_gte).strftime("%Y-%m-%d"),
                  "expiration_date_lte": pd.Timestamp(exp_lte).strftime("%Y-%m-%d"),
                  "strike_price_gte": strike_gte, "strike_price_lte": strike_lte, "limit": 10000}
        rows = self._paged("/v2/options/contracts", params, "option_contracts", base=REF_URL)
        df = pd.DataFrame([{"symbol": r["symbol"], "type": r["type"], "strike": float(r["strike_price"]),
                            "expiration": r["expiration_date"]} for r in rows],
                          columns=["symbol", "type", "strike", "expiration"])
        return df

    def option_quotes_latest(self, symbols: Iterable[str], feed: str = "indicative") -> pd.DataFrame:
        """Latest option quotes. Columns: symbol, bid, ask, t. 'indicative' is the feed a paper /
        free account gets (OPRA needs a subscription); it is delayed, so a quote read at the 15:45
        decision is not the live 15:45 market (forward.py says so in its report)."""
        js = self._get("/v1beta1/options/quotes/latest", {"symbols": ",".join(symbols), "feed": feed})
        rows = [{"symbol": k, "bid": float(v.get("bp") or 0), "ask": float(v.get("ap") or 0), "t": v.get("t")}
                for k, v in (js.get("quotes") or {}).items()]
        return pd.DataFrame(rows, columns=["symbol", "bid", "ask", "t"])

    def option_bars(self, symbols: Iterable[str], timeframe: str, start, end) -> pd.DataFrame:
        """Option bars. Columns: symbol, t (NY time), o, h, l, c, v (+ n, vw when sent)."""
        params = {"symbols": ",".join(symbols), "timeframe": timeframe,
                  "start": _utc(start), "end": _utc(min(_ts(end), pd.Timestamp.now(tz="UTC")
                                                       - pd.Timedelta(minutes=16))),
                  "limit": 10000}
        rows = self._paged("/v1beta1/options/bars", params, "bars")
        if not rows:
            return pd.DataFrame(columns=["symbol", "t", "v"])
        df = pd.DataFrame(rows).rename(columns={"S": "symbol"})
        df["t"] = pd.to_datetime(df["t"], utc=True).dt.tz_convert(NY)
        return df

    def bars(self, symbols: Iterable[str], timeframe: str, start: datetime, end: datetime) -> pd.DataFrame:
        """Split-adjusted bars. Columns: symbol, t (NY time), o, h, l, c, v, vw, n."""
        syms = list(symbols)
        # Free plans serve SIP only for data older than 15 minutes. Asking for a range
        # that reaches "now" gets HTTP 403 for the whole request, so stop 16 min ago.
        latest = pd.Timestamp.now(tz="UTC") - pd.Timedelta(minutes=16)
        end = min(_ts(end), latest)
        if _ts(start) >= end:
            return bars_frame([])
        params = {
            "symbols": ",".join(syms),
            "timeframe": timeframe,
            "start": _utc(start),
            "end": _utc(end),
            "limit": 10000,
            "adjustment": "split",
            "feed": self.feed,
        }
        try:
            rows = self._paged("/v2/stocks/bars", params, "bars")
        except DataError as e:
            if "HTTP 403" in str(e):
                # Never fall back to IEX: IEX volume is ~3% of the market and mixing
                # feeds silently corrupts every volume feature (first run, 2026-12-10).
                raise DataError(f"{e}: feed {self.feed!r} refused for this range; not mixing feeds") from e
            raise
        return bars_frame(rows)

    def recent_bars(self, symbols: Iterable[str], timeframe: str, start: datetime, end: datetime) -> pd.DataFrame:
        """Bars up to now from the IEX feed, for a decision price only (forward test).

        The SIP feed is 15 minutes late on this plan, so a 15:45 decision would see 15:29.
        IEX is real time. Its prices track SIP; its volume does not, so callers use the
        close only, never volume, and never mix these rows into the SIP tables.
        """
        params = {
            "symbols": ",".join(symbols),
            "timeframe": timeframe,
            "start": _utc(start),
            "end": _utc(end),
            "limit": 10000,
            "adjustment": "split",
            "feed": "iex",
        }
        return bars_frame(self._paged("/v2/stocks/bars", params, "bars"))

    def session(self, day) -> Optional[dict]:
        """The trading session on `day` as {"open": ts, "close": ts} in NY time, None if closed."""
        d = pd.Timestamp(day).strftime("%Y-%m-%d")
        rows = self._get("/v2/calendar", {"start": d, "end": d}, base=REF_URL)
        rows = rows if isinstance(rows, list) else []
        for r in rows:
            if r.get("date") == d:
                return {"open": pd.Timestamp(f"{d} {r['open']}").tz_localize(NY),
                        "close": pd.Timestamp(f"{d} {r['close']}").tz_localize(NY)}
        return None

    def news(self, symbols: Iterable[str], start: datetime, end: datetime) -> List[dict]:
        params = {
            "symbols": ",".join(symbols),
            "start": _utc(start),
            "end": _utc(end),
            "limit": 50,
            "sort": "asc",
            "include_content": "false",
        }
        rows = self._paged("/v1beta1/news", params, "news")
        return [
            {"id": r.get("id"), "t": r.get("created_at"), "headline": r.get("headline", ""),
             "symbols": r.get("symbols", []), "source": r.get("source", "")}
            for r in rows
        ]


def bars_frame(rows: List[dict]) -> pd.DataFrame:
    cols = ["symbol", "t", "o", "h", "l", "c", "v", "vw", "n"]
    if not rows:
        return pd.DataFrame(columns=cols)
    df = pd.DataFrame(rows).rename(columns={"S": "symbol"})
    df["t"] = pd.to_datetime(df["t"], utc=True).dt.tz_convert(NY)
    for c in cols:
        if c not in df:
            df[c] = float("nan")
    return df[cols].sort_values(["symbol", "t"]).reset_index(drop=True)
