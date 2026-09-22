"""Broker interface, the Alpaca paper implementation, and a fake for tests.

Only the paper endpoint exists here (see config.PAPER_BASE_URL). There is no
base-URL override.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Protocol

from atlas import config
from atlas.execute.types import (
    Account, BrokerError, Clock, Fill, Order, OptionContract, OptionQuote, Position,
    account_from_json, fill_from_json, option_contract_from_json, option_quote_from_json,
    order_from_json, position_from_json,
)


class Broker(Protocol):
    def account(self) -> Account: ...
    def positions(self) -> List[Position]: ...
    def orders(self, status: str = "all", after: Optional[str] = None, limit: int = 500) -> List[Order]: ...
    def order(self, order_id: str) -> Order: ...
    def fills(self, after: Optional[str] = None) -> List[Fill]: ...
    def clock(self) -> Clock: ...
    def is_trading_day(self, date_str: str) -> bool: ...
    def submit_market(self, symbol: str, side: str, *, qty: Optional[float] = None,
                      notional: Optional[float] = None, client_order_id: Optional[str] = None) -> Order: ...
    def option_contracts(self, underlying_symbol: str, expiration_date_gte: Optional[str] = None,
                        expiration_date_lte: Optional[str] = None, type: Optional[str] = None) -> List[OptionContract]: ...
    def option_quotes(self, underlying_symbol: str) -> Dict[str, OptionQuote]: ...


def new_client_order_id(strategy: Optional[str] = None) -> str:
    """Generate a client order ID, optionally encoding the opening strategy.

    Format: "atlas-{strategy}-{uuid}" or "atlas-{uuid}" if no strategy.

    The strategy prefix allows recovering which rule opened a position when
    computing hold time for exits. Without this, we would need a separate
    strategy column (not yet added to schema).

    Args:
        strategy: Optional strategy name (e.g., "willr_oversold"). Phase 1 has only one,
                  but the prefix future-proofs for V2-011a (multi-strategy scanner).
    """
    suffix = uuid.uuid4().hex[:16]
    if strategy:
        return f"atlas-{strategy}-{suffix}"
    return f"atlas-{suffix}"


# --------------------------------------------------------------------------- #
# Alpaca paper
# --------------------------------------------------------------------------- #

class AlpacaPaper:
    def __init__(self, creds: Optional[config.Credentials] = None, timeout: float = 20.0):
        self._creds = creds or config.load_credentials()
        self._timeout = timeout
        self.base = config.PAPER_BASE_URL
        self.data_base = config.DATA_BASE_URL

    def __repr__(self) -> str:
        return f"AlpacaPaper({self.base})"

    def _request(self, method: str, path: str, params: Optional[dict] = None,
                 body: Optional[dict] = None) -> Any:
        """Make a request to the trading API (account, positions, orders, etc.).

        Uses PAPER_BASE_URL (https://paper-api.alpaca.markets).
        """
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("APCA-API-KEY-ID", self._creds.key_id)
        req.add_header("APCA-API-SECRET-KEY", self._creds.secret)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                raw = resp.read().decode()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")
            raise BrokerError(config.redact(f"{method} {path} -> HTTP {e.code}: {detail}", self._creds)) from None
        except urllib.error.URLError as e:
            raise BrokerError(config.redact(f"{method} {path} -> {e.reason}", self._creds)) from None

    def _data_request(self, method: str, path: str, params: Optional[dict] = None) -> Any:
        """Make a request to the market data API (bars, quotes, snapshots, etc.).

        Uses DATA_BASE_URL (https://data.alpaca.markets).
        V2-018 Part 3: Market data endpoints use a different base URL than trading endpoints.
        Calling /v2/stocks/snapshots on paper-api.alpaca.markets returns HTTP 404.
        """
        url = self.data_base + path
        if params:
            url += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        req = urllib.request.Request(url, method=method)
        req.add_header("APCA-API-KEY-ID", self._creds.key_id)
        req.add_header("APCA-API-SECRET-KEY", self._creds.secret)
        req.add_header("Accept", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                raw = resp.read().decode()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")
            raise BrokerError(config.redact(f"{method} {path} -> HTTP {e.code}: {detail}", self._creds)) from None
        except urllib.error.URLError as e:
            raise BrokerError(config.redact(f"{method} {path} -> {e.reason}", self._creds)) from None

    def account(self) -> Account:
        return account_from_json(self._request("GET", "/v2/account"))

    def positions(self) -> List[Position]:
        return [position_from_json(p) for p in self._request("GET", "/v2/positions")]

    def orders(self, status: str = "all", after: Optional[str] = None, limit: int = 500) -> List[Order]:
        out: List[Order] = []
        params = {"status": status, "limit": min(limit, 500), "direction": "asc", "after": after}
        while True:
            page = self._request("GET", "/v2/orders", params=params)
            out.extend(order_from_json(o) for o in page)
            if len(page) < params["limit"]:
                return out
            params["after"] = page[-1]["submitted_at"]

    def order(self, order_id: str) -> Order:
        return order_from_json(self._request("GET", f"/v2/orders/{order_id}"))

    def fills(self, after: Optional[str] = None) -> List[Fill]:
        out: List[Fill] = []
        params: Dict[str, Any] = {"direction": "asc", "page_size": 100, "after": after}
        while True:
            page = self._request("GET", "/v2/account/activities/FILL", params=params)
            out.extend(fill_from_json(f) for f in page)
            if len(page) < 100:
                return out
            params["page_token"] = page[-1]["id"]

    def clock(self) -> Clock:
        j = self._request("GET", "/v2/clock")
        from atlas.execute.types import _parse_iso
        return Clock(_parse_iso(j["timestamp"]), bool(j["is_open"]),
                     _parse_iso(j["next_open"]), _parse_iso(j["next_close"]))

    def is_trading_day(self, date_str: str) -> bool:
        """Check if a date is a trading day using Alpaca's market calendar.

        T-1: Replaces hours_until_open > 24 heuristic which fails on Sunday after
        09:30 ET (next open is <24h away but market is still closed).

        Args:
            date_str: Date in YYYY-MM-DD format

        Returns:
            True if the date is a trading day (market open), False otherwise
            (weekend or holiday)
        """
        # Query a single day by setting start=end
        calendar = self._request("GET", "/v2/calendar", params={"start": date_str, "end": date_str})
        # Calendar returns only trading days; empty list means weekend/holiday
        return len(calendar) > 0

    def submit_market(self, symbol: str, side: str, *, qty: Optional[float] = None,
                      notional: Optional[float] = None, client_order_id: Optional[str] = None) -> Order:
        if (qty is None) == (notional is None):
            raise BrokerError("exactly one of qty or notional is required")
        body: Dict[str, Any] = {
            "symbol": symbol, "side": side, "type": "market", "time_in_force": "day",
            "client_order_id": client_order_id or new_client_order_id(),
        }
        if qty is not None:
            body["qty"] = str(qty)
        else:
            body["notional"] = str(round(notional, 2))
        return order_from_json(self._request("POST", "/v2/orders", body=body))

    def wait_for_terminal(self, order_id: str, timeout_s: float = 60, poll_s: float = 2) -> Order:
        deadline = time.time() + timeout_s
        while True:
            o = self.order(order_id)
            if o.status in ("filled", "canceled", "expired", "rejected", "done_for_day"):
                return o
            if time.time() > deadline:
                return o
            time.sleep(poll_s)

    def option_contracts(self, underlying_symbol: str, expiration_date_gte: Optional[str] = None,
                        expiration_date_lte: Optional[str] = None, type: Optional[str] = None) -> List[OptionContract]:
        """Find option contracts for an underlying symbol.

        Args:
            underlying_symbol: Stock ticker (e.g. "AAPL")
            expiration_date_gte: Filter expiration >= this date (YYYY-MM-DD)
            expiration_date_lte: Filter expiration <= this date (YYYY-MM-DD)
            type: Filter by "call" or "put"

        Returns:
            List of OptionContract objects matching filters
        """
        params = {
            "underlying_symbols": underlying_symbol,
            "status": "active",
            "limit": 500,
        }
        if expiration_date_gte:
            params["expiration_date_gte"] = expiration_date_gte
        if expiration_date_lte:
            params["expiration_date_lte"] = expiration_date_lte
        if type:
            params["type"] = type

        out: List[OptionContract] = []
        while True:
            page = self._request("GET", "/v2/options/contracts", params=params)
            if not page:
                return out
            contracts = page if isinstance(page, list) else page.get("option_contracts", [])
            out.extend(option_contract_from_json(c) for c in contracts)
            # Pagination: if we got a full page, there might be more
            if len(contracts) < 500:
                return out
            # Use page_token if provided
            if isinstance(page, dict) and "next_page_token" in page:
                params["page_token"] = page["next_page_token"]
            else:
                return out

    def option_quotes(self, underlying_symbol: str) -> Dict[str, OptionQuote]:
        """Get latest quotes for all option contracts of an underlying.

        Uses the option chain snapshot endpoint from the data API.

        Args:
            underlying_symbol: Stock ticker (e.g. "AAPL")

        Returns:
            Dict mapping contract symbol -> OptionQuote
        """
        # Option chain snapshots are on the data API, not trading API
        url = f"https://data.alpaca.markets/v1beta1/options/snapshots/{underlying_symbol}"
        params = {"feed": "indicative"}  # Free delayed feed for paper
        req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params))
        req.add_header("APCA-API-KEY-ID", self._creds.key_id)
        req.add_header("APCA-API-SECRET-KEY", self._creds.secret)
        req.add_header("Accept", "application/json")

        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                raw = resp.read().decode()
                data = json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")
            raise BrokerError(config.redact(f"GET option snapshots -> HTTP {e.code}: {detail}", self._creds)) from None
        except urllib.error.URLError as e:
            raise BrokerError(config.redact(f"GET option snapshots -> {e.reason}", self._creds)) from None

        # Response format: {"snapshots": {"SYMBOL": {snapshot}, ...}}
        snapshots = data.get("snapshots", {})
        return {symbol: option_quote_from_json(symbol, snap) for symbol, snap in snapshots.items()}


# --------------------------------------------------------------------------- #
# Fake broker for tests
# --------------------------------------------------------------------------- #

def _now_iso() -> str:
    """Global fallback for when broker instance is not available."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class FakeBroker:
    """Deterministic in-memory broker. Fills market orders at self.prices[symbol].

    Behaves like Alpaca in the ways Phase 0 depends on: fills appear as FILL
    activities, positions are Σ fills, cash moves by fill value, and
    daytrade_count increments when a symbol is opened and closed the same day.
    """

    def __init__(self, cash: float = 2000.0, prices: Optional[Dict[str, float]] = None):
        self.cash = cash
        self.prices = prices or {}
        self._orders: Dict[str, Order] = {}
        self._fills: List[Fill] = []
        self.daytrade_count = 0
        # Z-3: is_open removed - now a property reading from self._clock
        self._opened_today: Dict[str, str] = {}   # symbol -> date opened
        # Z-3: _today derived from clock, not datetime.now()
        self.calls: List[str] = []
        # Z-3/U-4: Fixed default clock for deterministic tests (2026-09-21 09:25 ET, Monday before market open)
        # Tests use set_clock() to change time
        from zoneinfo import ZoneInfo
        default_time = datetime(2026, 9, 21, 9, 25, 0, tzinfo=ZoneInfo("America/New_York"))
        self._clock = Clock(
            timestamp=default_time.astimezone(ZoneInfo("UTC")),
            is_open=False,  # Before 9:30 AM market open
            next_open=datetime(2026, 9, 21, 9, 30, 0, tzinfo=ZoneInfo("America/New_York")),
            next_close=datetime(2026, 9, 21, 16, 0, 0, tzinfo=ZoneInfo("America/New_York"))
        )
        # Z-3/U-4: Holidays set for honest is_trading_day() logic
        self.holidays = {
            "2026-01-01",  # New Year's Day
            "2026-01-19",  # Martin Luther King Jr. Day
            "2026-02-16",  # Presidents' Day
            "2026-04-03",  # Good Friday
            "2026-05-25",  # Memorial Day
            "2026-06-19",  # Juneteenth
            "2026-07-03",  # Independence Day (observed)
            "2026-09-07",  # Labor Day
            "2026-11-26",  # Thanksgiving
            "2026-12-25",  # Christmas
        }

    # Z-3: ONE CLOCK - is_open and _today are properties derived from self._clock
    @property
    def is_open(self) -> bool:
        """Market open status from the clock."""
        return self._clock.is_open

    @is_open.setter
    def is_open(self, value: bool):
        """Update clock's is_open status."""
        from zoneinfo import ZoneInfo
        self._clock = Clock(
            timestamp=self._clock.timestamp,
            is_open=value,
            next_open=self._clock.next_open,
            next_close=self._clock.next_close
        )

    @property
    def _today(self) -> str:
        """Today's date derived from clock timestamp."""
        from zoneinfo import ZoneInfo
        return self._clock.timestamp.astimezone(ZoneInfo("America/New_York")).date().isoformat()

    def set_clock(self, et_datetime, is_open: bool):
        """Set the broker's clock to a specific ET datetime and market status.

        Z-3: Tests use this instead of setting broker.is_open or broker._clock directly.

        Args:
            et_datetime: datetime in America/New_York timezone
            is_open: Whether market is open at this time
        """
        from zoneinfo import ZoneInfo
        # Compute reasonable next_open and next_close based on the datetime and is_open
        # If market is closed before 9:30 AM, next open is today at 9:30 AM
        # If market is open, next close is today at 4:00 PM
        # This is a simplified heuristic for tests
        et_time = et_datetime.astimezone(ZoneInfo("America/New_York"))
        if is_open:
            next_open = et_time  # Already open
            next_close = et_time.replace(hour=16, minute=0, second=0, microsecond=0)
        else:
            if et_time.hour < 9 or (et_time.hour == 9 and et_time.minute < 30):
                # Before market open today
                next_open = et_time.replace(hour=9, minute=30, second=0, microsecond=0)
            else:
                # After market close - next open is next trading day at 9:30
                from datetime import timedelta
                next_day = et_time + timedelta(days=1)
                while next_day.weekday() >= 5:  # Skip weekends
                    next_day += timedelta(days=1)
                next_open = next_day.replace(hour=9, minute=30, second=0, microsecond=0)
            next_close = et_time.replace(hour=16, minute=0, second=0, microsecond=0)

        self._clock = Clock(
            timestamp=et_datetime.astimezone(ZoneInfo("UTC")),
            is_open=is_open,
            next_open=next_open,
            next_close=next_close
        )

    # --- reads
    def account(self) -> Account:
        self.calls.append("account")
        equity = self.cash + sum(p.market_value or 0 for p in self.positions())
        return Account(equity=equity, cash=self.cash, spendable=self.cash,
                       daytrade_count=self.daytrade_count, multiplier=1,
                       options_trading_level=2,
                       raw={"cash": self.cash, "equity": equity})

    def positions(self) -> List[Position]:
        qty: Dict[str, float] = {}
        cost: Dict[str, float] = {}
        for f in self._fills:
            qty[f.symbol] = qty.get(f.symbol, 0.0) + f.signed_qty
            if f.side == "buy":
                cost[f.symbol] = cost.get(f.symbol, 0.0) + f.value
        out = []
        for s, q in qty.items():
            if abs(q) > 1e-9:
                px = self.prices.get(s, 0.0)
                avg = cost.get(s, 0.0) / max(sum(f.qty for f in self._fills if f.symbol == s and f.side == "buy"), 1e-9)
                out.append(Position(s, q, avg, q * px, q * (px - avg), raw={}))
        return out

    def orders(self, status: str = "all", after: Optional[str] = None, limit: int = 500) -> List[Order]:
        return list(self._orders.values())

    def order(self, order_id: str) -> Order:
        return self._orders[order_id]

    def fills(self, after: Optional[str] = None) -> List[Fill]:
        return list(self._fills)

    def clock(self) -> Clock:
        """Return the fixed clock (or test-overridden clock).

        U-4: Returns self._clock (fixed at 2026-09-21 09:25 ET Monday by default).
        Tests can override self._clock to simulate different dates/times.
        """
        return self._clock

    def is_trading_day(self, date_str: str) -> bool:
        """Honest market calendar check: weekday logic + holidays set.

        U-4: Returns True for weekdays (Mon-Fri) that are not in self.holidays.
        Z-3: Avoids datetime.strptime() to prevent issues with mocked datetime in tests.

        Args:
            date_str: Date in YYYY-MM-DD format

        Returns:
            True if date is a weekday and not a holiday, False otherwise
        """
        # Check if date is a holiday
        if date_str in self.holidays:
            return False
        # Parse date manually to avoid datetime.strptime() which breaks when datetime is mocked
        # date_str format: YYYY-MM-DD
        parts = date_str.split("-")
        year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
        # Use date() constructor directly (not affected by datetime mocking)
        from datetime import date
        dt = date(year, month, day)
        return dt.weekday() < 5  # Monday=0, Friday=4

    # --- writes
    def submit_market(self, symbol: str, side: str, *, qty: Optional[float] = None,
                      notional: Optional[float] = None, client_order_id: Optional[str] = None) -> Order:
        if (qty is None) == (notional is None):
            raise BrokerError("exactly one of qty or notional is required")
        if symbol not in self.prices:
            raise BrokerError(f"no price configured for {symbol}")
        px = self.prices[symbol]
        if qty is None:
            qty = round(notional / px, 9)
        oid = uuid.uuid4().hex
        coid = client_order_id or new_client_order_id()
        if side == "buy" and qty * px > self.cash + 1e-9:
            o = Order(oid, coid, symbol, side, qty, notional, "market", "day", "rejected",
                      self._timestamp_iso(), 0.0, None, raw={"reject_reason": "insufficient buying power"})
            self._orders[oid] = o
            return o
        held = sum(f.signed_qty for f in self._fills if f.symbol == symbol)
        if side == "sell" and qty > held + 1e-9:
            o = Order(oid, coid, symbol, side, qty, notional, "market", "day", "rejected",
                      self._timestamp_iso(), 0.0, None, raw={"reject_reason": "insufficient qty"})
            self._orders[oid] = o
            return o
        # W-1: Market closed - order accepted but pending the next session
        # Status="new" matches Alpaca's real behavior for pre-open submissions
        if not self.is_open:
            o = Order(oid, coid, symbol, side, qty, notional, "market", "day", "new",
                      self._timestamp_iso(), 0.0, None, raw={})
            self._orders[oid] = o
            return o
        # H-1: Advance clock by 1 second before creating fill to ensure fill.filled_at > snapshot.taken_at
        # Mirrors real-world latency and prevents false drift in reconcile when operations happen in quick succession
        if self._clock is not None:
            from datetime import timedelta
            from dataclasses import replace
            self._clock = replace(self._clock, timestamp=self._clock.timestamp + timedelta(seconds=1))
        fill = Fill(uuid.uuid4().hex, oid, symbol, side, qty, px, self._timestamp_iso(), raw={})
        self._fills.append(fill)
        self.cash += -fill.value if side == "buy" else fill.value
        if side == "buy":
            self._opened_today.setdefault(symbol, self._today)
        elif self._opened_today.get(symbol) == self._today:
            self.daytrade_count += 1
        o = Order(oid, coid, symbol, side, qty, notional, "market", "day", "filled",
                  self._timestamp_iso(), qty, px, raw={})
        self._orders[oid] = o
        return o

    def wait_for_terminal(self, order_id: str, timeout_s: float = 0, poll_s: float = 0) -> Order:
        return self._orders[order_id]

    def option_contracts(self, underlying_symbol: str, expiration_date_gte: Optional[str] = None,
                        expiration_date_lte: Optional[str] = None, type: Optional[str] = None) -> List[OptionContract]:
        """Stub for tests - returns empty list."""
        return []

    def option_quotes(self, underlying_symbol: str) -> Dict[str, OptionQuote]:
        """Stub for tests - returns empty dict."""
        return {}

    # --- test helpers
    def _timestamp_iso(self) -> str:
        """Return ISO timestamp - uses mocked clock if set, otherwise real time."""
        if self._clock is not None:
            return self._clock.timestamp.isoformat().replace("+00:00", "Z")
        return _now_iso()

    def wipe_local_only(self) -> None:
        """No-op: the broker is the source of truth; nothing to wipe here."""

    def inject_external_fill(self, symbol: str, side: str, qty: float, price: float) -> Fill:
        """Simulate a fill Atlas did not submit (e.g. made in the dashboard)."""
        # H-1: Advance clock by 1 second before creating fill (consistent with submit_market)
        if self._clock is not None:
            from datetime import timedelta
            from dataclasses import replace
            self._clock = replace(self._clock, timestamp=self._clock.timestamp + timedelta(seconds=1))
        oid = uuid.uuid4().hex
        f = Fill(uuid.uuid4().hex, oid, symbol, side, qty, price, self._timestamp_iso(), raw={})
        self._fills.append(f)
        self._orders[oid] = Order(oid, "manual", symbol, side, qty, None, "market", "day",
                                  "filled", self._timestamp_iso(), qty, price, raw={})
        self.cash += -f.value if side == "buy" else f.value
        return f
