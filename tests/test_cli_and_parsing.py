"""CLI runs end to end against the fake broker; Alpaca JSON shapes parse."""
import pytest

from atlas import cli
from atlas.execute.broker import FakeBroker
from atlas.execute.types import account_from_json, fill_from_json, order_from_json, position_from_json


@pytest.fixture
def fake_cli(monkeypatch):
    fb = FakeBroker(cash=2000.0, prices={"SPY": 500.0})
    monkeypatch.setattr(cli, "_broker", lambda: fb)
    return fb


def test_smoke_then_front_then_close(fake_cli, capsys):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    monday_1000 = datetime(2026, 9, 21, 10, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    fake_cli.set_clock(monday_1000, is_open=True)
    assert cli.main(["smoke", "SPY", "10"]) == 0
    out = capsys.readouterr().out
    assert "PHASE 0 PASS" in out and "drift: 0" in out
    assert "cash_derived: 1990.0" in out

    assert cli.main(["front"]) == 0
    out = capsys.readouterr().out
    assert "Completed forward trades: 0" in out and "open positions: 1  SPY(0.02)" in out

    assert cli.main(["close", "SPY"]) == 0
    out = capsys.readouterr().out
    assert "exit SPY: order" in out and "drift: 0" in out
    assert cli.main(["front"]) == 0
    assert "Completed forward trades: 1" in capsys.readouterr().out


def test_smoke_refuses_when_market_closed(fake_cli, capsys):
    fake_cli.is_open = False
    assert cli.main(["smoke"]) == 2
    assert "market closed" in capsys.readouterr().out


def test_smoke_refuses_when_atlas_ci_set(fake_cli, capsys, monkeypatch):
    """J-1: atlas smoke must refuse when ATLAS_CI=1 (CI must not place manual orders)."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    monday_1000 = datetime(2026, 9, 21, 10, 0, 0, tzinfo=ZoneInfo("America/New_York"))
    fake_cli.set_clock(monday_1000, is_open=True)

    monkeypatch.setenv("ATLAS_CI", "1")
    assert cli.main(["smoke", "SPY", "10"]) == 3
    out = capsys.readouterr().out
    assert "ATLAS_CI=1" in out or "CI" in out
    assert "refused" in out.lower() or "not allowed" in out.lower()


def test_status_and_reconcile(fake_cli, capsys):
    assert cli.main(["status"]) == 0
    assert "daytrade_count=0" in capsys.readouterr().out
    assert cli.main(["reconcile"]) == 0


def test_alpaca_json_shapes():
    acct = account_from_json({
        "equity": "2000", "cash": "2000", "non_marginable_buying_power": "2000",
        "daytrade_count": 0, "multiplier": "2", "options_trading_level": 2,
    })
    assert acct.spendable == 2000.0 and acct.multiplier == 2
    o = order_from_json({
        "id": "abc", "client_order_id": "atlas-1", "symbol": "SPY", "side": "buy",
        "qty": None, "notional": "10", "type": "market", "time_in_force": "day",
        "status": "filled", "submitted_at": "2026-09-08T14:30:00.1Z",
        "filled_qty": "0.02", "filled_avg_price": "500",
    })
    assert o.qty is None and o.notional == 10.0 and o.filled_qty == 0.02
    f = fill_from_json({
        "id": "20260908143000123::abc", "order_id": "abc", "symbol": "SPY", "side": "buy",
        "qty": "0.02", "price": "500", "transaction_time": "2026-09-08T14:30:00.123Z",
    })
    assert f.signed_qty == 0.02 and f.value == 10.0
    p = position_from_json({"symbol": "SPY", "qty": "0.02", "avg_entry_price": "500",
                            "market_value": "10.1", "unrealized_pl": "0.1", "side": "long"})
    assert p.qty == 0.02
