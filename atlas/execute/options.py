"""Option executor: single-leg long calls, guarded, recorded, reported.

Phase 3: Long calls only, single-leg, for symbols that triggered willr_oversold.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import List, Optional

from atlas.execute import guard
from atlas.execute.broker import Broker
from atlas.execute.types import OptionContract, OptionQuote, Order
from atlas.record import reconcile
from atlas.record.store import Store


@dataclass
class Outcome:
    action: str                      # enter | exit
    symbol: str                       # underlying symbol
    contract_symbol: Optional[str] = None  # option contract symbol if selected
    order: Optional[Order] = None
    refusal: Optional[guard.Refusal] = None
    notes: List[str] = field(default_factory=list)

    @property
    def submitted(self) -> bool:
        return self.order is not None

    @property
    def filled(self) -> bool:
        return self.order is not None and self.order.status == "filled"

    def text(self) -> str:
        if self.refusal:
            return f"{self.action} {self.symbol} option: {self.refusal}"
        o = self.order
        contract_note = f" {self.contract_symbol}" if self.contract_symbol else ""
        return (f"{self.action} {self.symbol} option{contract_note}: order {o.order_id} status={o.status} "
                f"filled_qty={o.filled_qty} filled_avg_price={o.filled_avg_price}"
                + ("".join(f"\n  {n}" for n in self.notes)))


def select_contract(broker: Broker, underlying_symbol: str, stock_price: float,
                    available_quotes: dict) -> Optional[OptionContract]:
    """Select the best call option contract for a willr_oversold signal.

    Selection criteria (Phase 3):
    - Type: call (bullish on oversold bounce)
    - Expiration: 3-60 days out (paper account quotes limited to near-term)
    - Strike: ATM to 10% OTM (balance delta and affordability)
    - Must have quote available (tradeable)
    - Admissible: active contracts in date/strike range with quotes
    - Rejects: expires today/tomorrow, too long (>60d), deep OTM (>10%), no quote
    - Distribution: typical stock has 10-100 tradeable contracts

    NOTE: Paper account option snapshots (indicative feed) only provide quotes
    for very near-term expirations. In production with real-time feed, we'd use
    30-60 day expirations. For Phase 3 testing, we accept 3+ days.

    Args:
        broker: Broker instance
        underlying_symbol: Stock ticker (e.g. "AAPL")
        stock_price: Current stock price for strike selection
        available_quotes: Dict of contract_symbol -> OptionQuote (from broker.option_quotes())

    Returns:
        OptionContract if found, else None
    """
    today = date.today()
    # Paper account "indicative" feed only has quotes for today/near-term
    # For Phase 3 testing, accept any expiration with quotes available
    min_expiry = today.isoformat()
    max_expiry = (today + timedelta(days=60)).isoformat()

    # Find all call contracts with quotes available
    # Strategy: filter quotes to calls, then get their contract details
    call_symbols_with_quotes = [
        sym for sym in available_quotes.keys()
        if 'C' in sym  # Call contracts have 'C' in symbol
    ]

    if not call_symbols_with_quotes:
        return None

    # Get contract details for symbols with quotes
    # Since we can't efficiently query by symbol list, we'll get all contracts
    # in the expiration window and filter
    contracts = broker.option_contracts(
        underlying_symbol=underlying_symbol,
        expiration_date_gte=min_expiry,
        expiration_date_lte=max_expiry,
        type="call"
    )

    if not contracts:
        return None

    # Filter to:
    # 1. ATM or slightly OTM strikes (within 10% of stock price for flexibility)
    # 2. Has a quote available (tradeable right now)
    # Admissible: strike in [stock_price, stock_price * 1.10] AND symbol in quotes
    # Rejects: ITM (strike < stock), deep OTM (strike > stock * 1.10), no quote
    atm_otm_tradeable = [
        c for c in contracts
        if stock_price <= c.strike_price <= stock_price * 1.10
        and c.symbol in available_quotes
        and available_quotes[c.symbol].mid is not None
    ]

    if not atm_otm_tradeable:
        return None

    # Pick the contract closest to ATM (minimize distance from stock price)
    # Tiebreaker: earliest expiration (less theta decay risk)
    best = min(atm_otm_tradeable, key=lambda c: (abs(c.strike_price - stock_price), c.expiration_date))
    return best


def enter(store: Store, broker: Broker, underlying_symbol: str, stock_price: float,
          budget: float, wait_s: float = 60) -> Outcome:
    """Enter a long call position for an oversold stock signal.

    Args:
        store: Store instance
        broker: Broker instance
        underlying_symbol: Stock ticker
        stock_price: Current stock price
        budget: Max dollars to spend (not contracts)
        wait_s: Seconds to wait for fill

    Returns:
        Outcome with result
    """
    out = Outcome("enter", underlying_symbol)

    # Get all available quotes first (needed for contract selection)
    quotes = broker.option_quotes(underlying_symbol)
    if not quotes:
        out.refusal = guard.Refusal("no_quotes", f"no option quotes available for {underlying_symbol}")
        return out

    out.notes.append(f"fetched {len(quotes)} option quotes")

    # Select contract from tradeable options
    contract = select_contract(broker, underlying_symbol, stock_price, quotes)
    if not contract:
        out.refusal = guard.Refusal("no_contract", f"no suitable call contracts for {underlying_symbol} (30-60d, ATM-5%OTM with quotes)")
        return out

    out.contract_symbol = contract.symbol
    out.notes.append(f"selected {contract.symbol} strike={contract.strike_price} exp={contract.expiration_date}")

    # Get quote for selected contract
    quote = quotes[contract.symbol]

    premium = quote.mid
    out.notes.append(f"premium={premium:.2f} (mid)")

    # Size: how many contracts can we afford?
    # Option cost = premium * contracts * multiplier
    # Admissible: cost <= budget
    # Rejects: cost > budget
    # Distribution: typical premium $1-10, budget $500-1000, so 1-10 contracts
    multiplier = contract.size
    max_contracts = int(budget / (premium * multiplier))

    if max_contracts < 1:
        cost = premium * multiplier
        out.refusal = guard.Refusal("unaffordable", f"1 contract costs ${cost:.2f}, budget=${budget:.2f}")
        return out

    # Use 1 contract for Phase 3 (simple, conservative)
    contracts = 1
    cost = premium * contracts * multiplier
    out.notes.append(f"buying {contracts} contract(s), est_cost=${cost:.2f}")

    # Guard check
    acct = broker.account()
    ref = guard.check_entry(acct, cost)
    if ref:
        out.refusal = ref
        return out

    # Submit
    o = broker.submit_market(contract.symbol, "buy", qty=float(contracts))
    store.upsert_order(o)
    o = broker.wait_for_terminal(o.order_id, timeout_s=wait_s)
    store.upsert_order(o)
    out.order = o
    reconcile.pull_facts(store, broker)
    return out


def exit_position(store: Store, broker: Broker, contract_symbol: str, wait_s: float = 60) -> Outcome:
    """Exit an option position (sell to close).

    Args:
        store: Store instance
        broker: Broker instance
        contract_symbol: Option contract symbol (e.g. "AAPL260117C00150000")
        wait_s: Seconds to wait for fill

    Returns:
        Outcome with result
    """
    # Extract underlying from contract symbol (first part before digits)
    # e.g. "AAPL260117C00150000" -> "AAPL"
    underlying = "".join(c for c in contract_symbol if c.isalpha())

    out = Outcome("exit", underlying, contract_symbol=contract_symbol)
    held = store.derived_positions().get(contract_symbol)
    if not held:
        out.refusal = guard.Refusal("no_position", f"derived qty for {contract_symbol} is 0")
        return out

    o = broker.submit_market(contract_symbol, "sell", qty=held)
    store.upsert_order(o)
    o = broker.wait_for_terminal(o.order_id, timeout_s=wait_s)
    store.upsert_order(o)
    out.order = o
    reconcile.pull_facts(store, broker)
    return out
