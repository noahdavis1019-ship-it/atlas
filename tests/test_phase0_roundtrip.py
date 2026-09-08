"""Phase 0 against the fake broker: order → fill → recorded → reconciled, zero drift;
wipe → resync rebuilds; drift is detected, not smoothed over."""
import pytest

from atlas.execute import guard, stocks
from atlas.measure import pnl
from atlas.record import reconcile
from atlas.record.store import Store


def test_enter_then_reconcile_zero_drift(store, broker):
    before = reconcile.sync(store, broker)
    assert before.ok and before.facts["cash"] == 2000.0

    out = stocks.enter(store, broker, "SPY", notional=10.0)
    assert out.filled, out.text()
    assert out.order.filled_qty == pytest.approx(0.02)

    r = reconcile.reconcile(store, broker)
    assert r.ok, r.text()
    assert r.drift == []
    assert r.facts["cash_derived"] == pytest.approx(1990.0)
    assert r.facts["fills_since_snapshot"] == 1
    assert r.attempted == 3 and r.succeeded == 3 and r.skipped == 0
    assert store.derived_positions() == {"SPY": pytest.approx(0.02)}


def test_first_reconcile_reports_cash_as_skipped_not_passed(store, broker):
    r = reconcile.reconcile(store, broker)
    assert r.skipped == 1
    assert any("no prior snapshot" in x for x in r.reasons)
    assert r.ok  # no drift, but the skip is visible in the denominator


def test_external_fill_is_drift_until_synced(store, broker):
    reconcile.sync(store, broker)
    broker.inject_external_fill("AAPL", "buy", 1, 200.0)   # done in the dashboard, not by Atlas
    r = reconcile.reconcile(store, broker)
    kinds = sorted(d.kind for d in r.drift)
    assert kinds == ["cash", "order_missing_locally", "position_missing_locally"], r.text()
    reconcile.pull_facts(store, broker)
    r2 = reconcile.reconcile(store, broker)
    assert r2.ok, r2.text()


def test_wipe_then_resync_rebuilds(store, broker, tmp_path):
    reconcile.sync(store, broker)
    stocks.enter(store, broker, "SPY", notional=100.0)
    stocks.enter(store, broker, "AAPL", notional=200.0)
    counts_before = store.counts()
    assert counts_before["fills"] == 2

    path = store.path
    store.close()
    path.unlink()                      # the v1 incident, on purpose
    fresh = Store(path)
    assert fresh.counts()["fills"] == 0

    rep = reconcile.resync(fresh, broker)
    assert rep.kind == "resync" and rep.ok
    assert fresh.counts()["fills"] == 2 and fresh.counts()["orders"] == 2
    r = reconcile.reconcile(fresh, broker)
    assert r.ok, r.text()
    fresh.close()


def test_same_session_exit_refused(store, broker):
    reconcile.sync(store, broker)
    stocks.enter(store, broker, "SPY", notional=10.0)
    out = stocks.exit_position(store, broker, "SPY")
    assert out.refusal is not None and out.refusal.reason == "same_session_exit"
    assert broker.daytrade_count == 0
    assert store.derived_positions() == {"SPY": pytest.approx(0.02)}


def test_entry_refused_when_spendable_short(store, broker):
    broker.cash = 5.0
    out = stocks.enter(store, broker, "SPY", notional=10.0)
    assert out.refusal.reason == "spendable"
    assert "spendable=5.00 < cost=10.00" == out.refusal.detail
    assert store.counts()["orders"] == 0


def test_entry_refused_at_daytrade_limit(store, broker):
    broker.daytrade_count = guard.MAX_DAYTRADES
    out = stocks.enter(store, broker, "SPY", notional=10.0)
    assert out.refusal.reason == "daytrade_count"


def test_pnl_is_computed_from_fills_and_includes_fees(store, broker):
    # a completed trade, made of raw fills so no guard is involved
    broker.inject_external_fill("SPY", "buy", 2, 100.0)
    broker.inject_external_fill("SPY", "sell", 2, 110.0)
    reconcile.pull_facts(store, broker)
    trades = pnl.completed_trades(store)
    assert len(trades) == 1
    t = trades[0]
    fees_expected = (0.000003 * 2) + (0.0000206 * 220 + 0.000195 * 2 + 0.000003 * 2)
    assert t.fees == pytest.approx(fees_expected)
    assert t.realized_pnl == pytest.approx(20.0 - fees_expected)
    s = pnl.summary(store)
    assert s.completed_trades == 1 and s.wins == 1 and s.win_rate == 1.0


def test_open_position_is_not_a_trade(store, broker):
    broker.inject_external_fill("SPY", "buy", 1, 100.0)
    reconcile.pull_facts(store, broker)
    assert pnl.summary(store).completed_trades == 0


def test_store_has_no_metric_columns(store):
    cols = set()
    for table in ("orders", "fills", "snapshots", "runs"):
        cols |= {r[1] for r in store._conn.execute(f"PRAGMA table_info({table})")}
    for banned in ("return_pct", "pnl", "pnl_dollars", "profit_factor", "win_rate"):
        assert banned not in cols
