"""Stock executor: one entry or one exit, guarded, recorded, reported."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Union

from atlas.execute import guard
from atlas.execute.broker import Broker, new_client_order_id
from atlas.execute.types import Order
from atlas.record import reconcile
from atlas.record.store import Store


@dataclass
class Outcome:
    action: str                      # enter | exit
    symbol: str
    order: Optional[Order] = None
    refusal: Optional[guard.Refusal] = None
    notes: List[str] = field(default_factory=list)

    @property
    def submitted(self) -> bool:
        return self.order is not None

    @property
    def filled(self) -> bool:
        return self.order is not None and self.order.status == "filled"

    @property
    def pending(self) -> bool:
        """Order was accepted by broker but not filled yet (status=new, waiting for auction)."""
        return self.order is not None and self.order.status != "filled"

    def text(self) -> str:
        if self.refusal:
            return f"{self.action} {self.symbol}: {self.refusal}"
        o = self.order
        return (f"{self.action} {self.symbol}: order {o.order_id} status={o.status} "
                f"filled_qty={o.filled_qty} filled_avg_price={o.filled_avg_price}"
                + ("".join(f"\n  {n}" for n in self.notes)))


def enter(store: Store, broker: Broker, symbol: str, notional: float,
          wait_s: float = 60, strategy: Optional[str] = None) -> Outcome:
    """Enter a stock position.

    Args:
        strategy: Optional strategy name to encode in client_order_id. Used by V2-013 to
                  recover which rule opened the position when computing hold time for exits.
    """
    out = Outcome("enter", symbol)
    acct = broker.account()
    ref = guard.check_entry(acct, notional)
    if ref:
        out.refusal = ref
        return out
    coid = new_client_order_id(strategy=strategy)
    o = broker.submit_market(symbol, "buy", notional=notional, client_order_id=coid)
    store.upsert_order(o)
    o = broker.wait_for_terminal(o.order_id, timeout_s=wait_s)
    store.upsert_order(o)
    out.order = o
    reconcile.pull_facts(store, broker)
    return out


def exit_position(store: Store, broker: Broker, symbol: str, wait_s: float = 60) -> Outcome:
    out = Outcome("exit", symbol)
    held = store.derived_positions().get(symbol)
    if not held:
        out.refusal = guard.Refusal("no_position", f"derived qty for {symbol} is 0")
        return out
    o = broker.submit_market(symbol, "sell", qty=held)
    store.upsert_order(o)
    o = broker.wait_for_terminal(o.order_id, timeout_s=wait_s)
    store.upsert_order(o)
    out.order = o
    reconcile.pull_facts(store, broker)
    return out
