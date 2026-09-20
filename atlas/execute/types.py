"""Plain records of what Alpaca said. Names follow docs/GLOSSARY.md."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class Account:
    equity: float
    cash: float
    spendable: float          # non_marginable_buying_power
    daytrade_count: int
    multiplier: int
    options_trading_level: Optional[int]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(frozen=True)
class Position:
    symbol: str
    qty: float                # signed; Atlas is long-only so > 0
    avg_entry_price: float
    market_value: Optional[float]
    unrealized_pl: Optional[float]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(frozen=True)
class Order:
    order_id: str
    client_order_id: str
    symbol: str
    side: str                 # "buy" | "sell"
    qty: Optional[float]      # None for notional orders until filled
    notional: Optional[float]
    order_type: str           # "market" | "limit"
    time_in_force: str
    status: str
    submitted_at: str         # ISO-8601 as Alpaca gave it
    filled_qty: float
    filled_avg_price: Optional[float]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(frozen=True)
class Fill:
    """One execution. The atomic fact. From /v2/account/activities/FILL."""
    activity_id: str
    order_id: str
    symbol: str
    side: str
    qty: float
    price: float
    filled_at: str
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def signed_qty(self) -> float:
        return self.qty if self.side == "buy" else -self.qty

    @property
    def value(self) -> float:
        return self.qty * self.price


@dataclass(frozen=True)
class Clock:
    timestamp: datetime
    is_open: bool
    next_open: datetime
    next_close: datetime


@dataclass(frozen=True)
class OptionContract:
    """One tradable option contract from /v2/options/contracts."""
    symbol: str               # e.g. "AAPL260117C00150000"
    underlying_symbol: str    # e.g. "AAPL"
    expiration_date: str      # YYYY-MM-DD
    strike_price: float
    type: str                 # "call" | "put"
    style: str                # "american" | "european"
    size: int                 # contract multiplier, typically 100
    status: str               # "active" | "inactive"
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass(frozen=True)
class OptionQuote:
    """Latest quote for an option contract from option chain snapshot."""
    symbol: str
    bid: Optional[float]
    ask: Optional[float]
    mid: Optional[float]     # (bid + ask) / 2 if both present
    last_trade: Optional[float]
    raw: Dict[str, Any] = field(default_factory=dict, repr=False)


class BrokerError(RuntimeError):
    """Broker API failure: HTTP error, network failure, DNS error, etc."""
    pass


class AssetFilterError(RuntimeError):
    """Asset filter failure when loading tradable/fractionable symbols."""
    pass


def _f(x: Any) -> Optional[float]:
    return None if x is None or x == "" else float(x)


def _parse_iso(s: str) -> datetime:
    """Parse ISO-8601 timestamp string to datetime.

    Alpaca returns timestamps like: "2026-09-10T18:00:00Z" or "2026-09-10T18:00:00-04:00"
    """
    return datetime.fromisoformat(s.replace('Z', '+00:00'))


def account_from_json(j: Dict[str, Any]) -> Account:
    lvl = j.get("options_trading_level")
    return Account(
        equity=float(j["equity"]),
        cash=float(j["cash"]),
        spendable=float(j["non_marginable_buying_power"]),
        daytrade_count=int(j.get("daytrade_count", 0)),
        multiplier=int(float(j.get("multiplier", 1))),
        options_trading_level=None if lvl is None else int(lvl),
        raw=j,
    )


def position_from_json(j: Dict[str, Any]) -> Position:
    qty = float(j["qty"])
    if j.get("side") == "short":
        qty = -abs(qty)
    return Position(
        symbol=j["symbol"],
        qty=qty,
        avg_entry_price=float(j["avg_entry_price"]),
        market_value=_f(j.get("market_value")),
        unrealized_pl=_f(j.get("unrealized_pl")),
        raw=j,
    )


def order_from_json(j: Dict[str, Any]) -> Order:
    return Order(
        order_id=j["id"],
        client_order_id=j.get("client_order_id", ""),
        symbol=j["symbol"],
        side=j["side"],
        qty=_f(j.get("qty")),
        notional=_f(j.get("notional")),
        order_type=j.get("type", j.get("order_type", "")),
        time_in_force=j.get("time_in_force", ""),
        status=j["status"],
        submitted_at=j.get("submitted_at") or j.get("created_at") or "",
        filled_qty=float(j.get("filled_qty") or 0),
        filled_avg_price=_f(j.get("filled_avg_price")),
        raw=j,
    )


def fill_from_json(j: Dict[str, Any]) -> Fill:
    return Fill(
        activity_id=j["id"],
        order_id=j["order_id"],
        symbol=j["symbol"],
        side=j["side"],
        qty=float(j["qty"]),
        price=float(j["price"]),
        filled_at=j["transaction_time"],
        raw=j,
    )


def option_contract_from_json(j: Dict[str, Any]) -> OptionContract:
    return OptionContract(
        symbol=j["symbol"],
        underlying_symbol=j["underlying_symbol"],
        expiration_date=j["expiration_date"],
        strike_price=float(j["strike_price"]),
        type=j["type"],
        style=j.get("style", "american"),
        size=int(j.get("size", 100)),
        status=j.get("status", "active"),
        raw=j,
    )


def option_quote_from_json(symbol: str, j: Dict[str, Any]) -> OptionQuote:
    """Parse option quote from snapshot response.

    Snapshot structure (from docs):
    {
        "latestTrade": {"p": price, ...},
        "latestQuote": {"bp": bid, "ap": ask, ...},
        ...
    }
    """
    bid = None
    ask = None
    mid = None
    last_trade = None

    if "latestQuote" in j:
        q = j["latestQuote"]
        bid = _f(q.get("bp"))
        ask = _f(q.get("ap"))
        if bid is not None and ask is not None:
            mid = (bid + ask) / 2

    if "latestTrade" in j:
        t = j["latestTrade"]
        last_trade = _f(t.get("p"))

    return OptionQuote(
        symbol=symbol,
        bid=bid,
        ask=ask,
        mid=mid,
        last_trade=last_trade,
        raw=j,
    )
