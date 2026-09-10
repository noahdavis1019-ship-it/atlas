"""Test option P&L calculation with ×100 multiplier."""
from __future__ import annotations

from atlas.measure import pnl
from atlas.record.store import Store


def test_option_fill_value_includes_multiplier(tmp_path):
    """Option fills: $0.23 buy + $0.10 sell = −$13.00 realized (before fees).

    A $0.23 × 1 contract buy costs $23.00 (price × qty × 100).
    A $0.10 × 1 contract sell returns $10.00.
    Realized P&L before fees: $10.00 − $23.00 = −$13.00.

    v1 defect: computed as $0.10 − $0.23 = −$0.13 (missing ×100 multiplier).
    """
    store = Store(tmp_path / "test.sqlite")

    # Fake option contract symbol (OCC format: root + YYMMDD + C/P + strike×1000)
    symbol = "AAPL260117C00150000"  # AAPL Jan 17 2026 $150 call

    # Insert option fills: buy $0.23, sell $0.10
    store._conn.execute("""
        INSERT INTO fills (activity_id, order_id, symbol, side, qty, price, filled_at, raw, seen_at)
        VALUES
            ('fill_1', 'order_1', ?, 'buy', 1.0, 0.23, '2026-01-15T10:00:00Z', '{}', '2026-01-15T10:00:01Z'),
            ('fill_2', 'order_2', ?, 'sell', 1.0, 0.10, '2026-01-15T15:00:00Z', '{}', '2026-01-15T15:00:01Z')
    """, (symbol, symbol))
    store._conn.commit()

    # Compute P&L
    trades = pnl.completed_trades(store)

    assert len(trades) == 1, f"Expected 1 completed trade, got {len(trades)}"

    trade = trades[0]
    assert trade.symbol == symbol
    assert trade.qty == 1.0

    # The key assertion: option contract value includes ×100 multiplier
    # realized_pnl = exit_proceeds − entry_cost − fees
    # exit_proceeds = 1.0 × $0.10 × 100 = $10.00
    # entry_cost = 1.0 × $0.23 × 100 = $23.00
    # realized_pnl (before fees) = $10.00 − $23.00 = −$13.00

    # First check: entry_cost should be $23.00, not $0.23
    assert abs(trade.entry_cost - 23.00) < 0.01, (
        f"Expected entry_cost = $23.00 ($0.23 × 1 × 100), got ${trade.entry_cost:.2f}"
    )

    # Second check: exit_proceeds should be $10.00, not $0.10
    assert abs(trade.exit_proceeds - 10.00) < 0.01, (
        f"Expected exit_proceeds = $10.00 ($0.10 × 1 × 100), got ${trade.exit_proceeds:.2f}"
    )

    # Third check: realized_pnl should be ≈ −$13.00 (allowing for fees)
    # Fees for 2 option fills ≈ $0.08 total
    assert -13.10 < trade.realized_pnl < -12.90, (
        f"Expected realized P&L ≈ −$13.00 (±0.10 for fees), got ${trade.realized_pnl:.2f}. "
        f"If this is −$0.13, the ×100 multiplier is missing."
    )
