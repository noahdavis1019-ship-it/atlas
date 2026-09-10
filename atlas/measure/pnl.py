"""Metrics computed from stored fills. Nothing here is ever written back.

A *trade* is a completed round trip in one symbol: entry fills followed by exit
fills that bring derived qty to zero (GLOSSARY). Fees come from atlas.fees.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from atlas import fees
from atlas.record.store import Store


@dataclass
class Trade:
    symbol: str
    entry_fills: List[dict] = field(default_factory=list)
    exit_fills: List[dict] = field(default_factory=list)

    @property
    def is_option(self) -> bool:
        """Detect asset class: option symbols contain digits (e.g. AAPL260117C00150000)."""
        return any(c.isdigit() for c in self.symbol)

    @property
    def qty(self) -> float:
        return sum(f["qty"] for f in self.entry_fills)

    @property
    def entry_cost(self) -> float:
        """Option contract value: price × qty × 100; stock value: price × qty."""
        multiplier = 100 if self.is_option else 1
        return sum(f["qty"] * f["price"] * multiplier for f in self.entry_fills)

    @property
    def exit_proceeds(self) -> float:
        """Option contract value: price × qty × 100; stock value: price × qty."""
        multiplier = 100 if self.is_option else 1
        return sum(f["qty"] * f["price"] * multiplier for f in self.exit_fills)

    @property
    def fees(self) -> float:
        if self.is_option:
            return sum(fees.option_fill_fees(f["side"], int(f["qty"])).total
                       for f in self.entry_fills + self.exit_fills)
        else:
            return sum(fees.stock_fill_fees(f["side"], f["qty"], f["price"]).total
                       for f in self.entry_fills + self.exit_fills)

    @property
    def realized_pnl(self) -> float:
        return self.exit_proceeds - self.entry_cost - self.fees

    @property
    def return_pct(self) -> Optional[float]:
        return None if self.entry_cost == 0 else 100.0 * self.realized_pnl / self.entry_cost

    @property
    def opened_at(self) -> str:
        return self.entry_fills[0]["filled_at"]

    @property
    def closed_at(self) -> str:
        return self.exit_fills[-1]["filled_at"]


def completed_trades(store: Store) -> List[Trade]:
    """Walk fills per symbol in time order; a trade closes when derived qty hits 0."""
    out: List[Trade] = []
    open_by_symbol: Dict[str, Trade] = {}
    held: Dict[str, float] = {}
    for f in store.fills():
        row = dict(f)
        s = row["symbol"]
        t = open_by_symbol.setdefault(s, Trade(s))
        if row["side"] == "buy":
            t.entry_fills.append(row)
            held[s] = held.get(s, 0.0) + row["qty"]
        else:
            t.exit_fills.append(row)
            held[s] = held.get(s, 0.0) - row["qty"]
        if t.exit_fills and abs(held.get(s, 0.0)) < 1e-6:
            out.append(t)
            del open_by_symbol[s]
            held[s] = 0.0
    return out


@dataclass(frozen=True)
class Summary:
    completed_trades: int
    wins: int
    win_rate: Optional[float]
    avg_return_pct: Optional[float]
    total_pnl: float
    total_fees: float


def summary(store: Store) -> Summary:
    trades = completed_trades(store)
    n = len(trades)
    wins = sum(1 for t in trades if t.realized_pnl > 0)
    rets = [t.return_pct for t in trades if t.return_pct is not None]
    return Summary(
        completed_trades=n,
        wins=wins,
        win_rate=None if n == 0 else wins / n,
        avg_return_pct=None if not rets else sum(rets) / len(rets),
        total_pnl=sum(t.realized_pnl for t in trades),
        total_fees=sum(t.fees for t in trades),
    )
