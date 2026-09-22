"""Test W-1: submitted_pending vs refused distinction.

Test the Outcome.pending property directly without running the full nightly scan.
"""
from atlas.execute import stocks
from atlas.execute.broker import FakeBroker
from atlas.record.store import Store


def test_outcome_pending_property_when_market_closed(tmp_path):
    """Outcome.pending is True when order accepted but not filled (status=new).
    
    W-1: When market is closed, FakeBroker returns status=new (not filled).
    This should be detected as pending, not as refused or failed.
    """
    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0})
    
    # Market is closed by default (FakeBroker default clock: 09:25 ET)
    assert not broker.is_open, "Market should be closed"
    
    # Submit an order when market is closed
    result = stocks.enter(store, broker, "SPY", 100.0)
    
    # Should be pending (accepted but not filled)
    assert result.submitted, "Order should be submitted"
    assert result.pending, "Order should be pending (status=new)"
    assert not result.filled, "Order should not be filled (market closed)"
    assert result.refusal is None, "Order should not be refused"
    
    # Verify order status in store
    orders = store.orders()
    assert len(orders) == 1, f"Expected 1 order, got {len(orders)}"
    assert orders[0]["status"] == "new", f"Expected status=new, got {orders[0]['status']}"


def test_outcome_filled_property_when_market_open(tmp_path):
    """Outcome.filled is True when market is open and order fills immediately.
    
    W-1: When market is open, FakeBroker fills immediately (status=filled).
    """
    store = Store(tmp_path / "test.sqlite")
    broker = FakeBroker(cash=2000.0, prices={"SPY": 500.0})
    
    # Open the market
    broker.is_open = True
    assert broker.is_open, "Market should be open"
    
    # Submit an order when market is open
    result = stocks.enter(store, broker, "SPY", 100.0)
    
    # Should be filled immediately
    assert result.submitted, "Order should be submitted"
    assert result.filled, "Order should be filled (market open)"
    assert not result.pending, "Order should not be pending (already filled)"
    assert result.refusal is None, "Order should not be refused"
    
    # Verify order status in store
    orders = store.orders()
    assert len(orders) == 1, f"Expected 1 order, got {len(orders)}"
    assert orders[0]["status"] == "filled", f"Expected status=filled, got {orders[0]['status']}"
