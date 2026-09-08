"""Plain records of what Alpaca said. Names follow docs/GLOSSARY.md."""
from __future__ import annotations

from dataclasses import dataclass, field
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
    timestamp: str
    is_open: bool
    next_open: str
    next_close: str


class BrokerError(RuntimeError):
    pass


def _f(x: Any) -> Optional[float]:
    return None if x is None or x == "" else float(x)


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
