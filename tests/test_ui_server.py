"""Tests for the Atlas UI server (V2-003).

All tests use fake data in a temp ATLAS_HOME. No test reaches the paper endpoint.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pytest

from atlas.app import server


def _seed_nightly_run(conn: sqlite3.Connection, day: str, detail: dict) -> None:
    """Seed a nightly run for testing."""
    started_at = f"{day}T20:00:00Z"
    conn.execute(
        "INSERT INTO runs (kind, started_at, finished_at, attempted, succeeded, skipped, detail) VALUES (?,?,?,?,?,?,?)",
        ("nightly", started_at, f"{day}T20:05:00Z", 100, 10, 0, json.dumps(detail)),
    )
    conn.commit()


def _seed_fills(conn: sqlite3.Connection) -> None:
    """Seed fills for a completed trade."""
    conn.execute(
        "INSERT INTO fills (activity_id, order_id, symbol, side, qty, price, filled_at, raw, seen_at) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        ("f1", "o1", "AAPL", "buy", 10, 150.0, "2026-09-01T14:30:00Z", "{}", "2026-09-01T14:30:01Z"),
    )
    conn.execute(
        "INSERT INTO fills (activity_id, order_id, symbol, side, qty, price, filled_at, raw, seen_at) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        ("f2", "o2", "AAPL", "sell", 10, 155.0, "2026-09-02T14:30:00Z", "{}", "2026-09-02T14:30:01Z"),
    )
    conn.commit()


def _seed_snapshot(conn: sqlite3.Connection) -> None:
    """Seed a snapshot with open positions."""
    positions = [{"symbol": "SPY", "qty": 5, "avg_entry_price": 450.0}]
    conn.execute(
        "INSERT INTO snapshots (taken_at, equity, cash, spendable, daytrade_count, positions, raw) VALUES (?,?,?,?,?,?,?)",
        ("2026-09-08T16:00:00Z", 2500.0, 250.0, 250.0, 0, json.dumps(positions), "{}"),
    )
    conn.commit()


def test_api_state_empty_store(tmp_path: Path, monkeypatch):
    """When the store is empty, /api/state returns zeros with nightly_run=null."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    from atlas.record.store import Store

    store = Store()
    store.close()

    conn = server._open_store_readonly(tmp_path / "atlas.sqlite")
    state = server.api_state(conn, {})
    conn.close()

    assert state["summary"]["completed_trades"] == 0
    assert state["summary"]["win_rate"] is None
    assert state["open_positions"] == 0
    assert state["nightly_run"] is None
    assert len(state["all_runs"]) == 0
    assert len(state["dots"]) == 30


def test_nightly_run_stage_counts_roundtrip(tmp_path: Path, monkeypatch):
    """A seeded nightly run's stage counts survive the roundtrip through /api/state."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    from atlas.record.store import Store

    store = Store()
    detail = {
        "evaluated": 500,
        "crossed": 50,
        "passed_filters": 10,
        "sized": 8,
        "submitted": 5,
        "filled": 3,
        "refused": 3,
        "reasons": ["spendable=100 < cost=150", "spendable=100 < cost=200"],
    }
    _seed_nightly_run(store._conn, "2026-09-08", detail)
    store.close()

    conn = server._open_store_readonly(tmp_path / "atlas.sqlite")
    state = server.api_state(conn, {})
    conn.close()

    nr = state["nightly_run"]
    assert nr is not None
    assert nr["detail"]["evaluated"] == 500
    assert nr["detail"]["crossed"] == 50
    assert nr["detail"]["passed_filters"] == 10
    assert nr["detail"]["sized"] == 8
    assert nr["detail"]["submitted"] == 5
    assert nr["detail"]["filled"] == 3
    assert nr["detail"]["refused"] == 3
    assert len(nr["detail"]["reasons"]) == 2


def test_error_reason_yields_red_dot(tmp_path: Path, monkeypatch):
    """A run with 'error:' in reasons yields a red dot."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    from atlas.record.store import Store

    store = Store()
    detail = {
        "evaluated": 500,
        "crossed": 0,
        "filled": 0,
        "reasons": ["error: data fetch failed"],
    }
    today = date.today().isoformat()
    _seed_nightly_run(store._conn, today, detail)
    store.close()

    conn = server._open_store_readonly(tmp_path / "atlas.sqlite")
    dots = server._dots_30_days(conn)
    conn.close()

    # Find today's dot
    today_dot = next(d for d in dots if d["date"] == today)
    assert today_dot["color"] == "red"


def test_summary_with_completed_trade(tmp_path: Path, monkeypatch):
    """Summary metrics computed from fills."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    from atlas.record.store import Store

    store = Store()
    _seed_fills(store._conn)
    store.close()

    conn = server._open_store_readonly(tmp_path / "atlas.sqlite")
    summary = server._summary_from_store(conn)
    conn.close()

    assert summary["completed_trades"] == 1
    assert summary["wins"] == 1
    assert summary["win_rate"] == 1.0
    # Entry: 10 * 150 = 1500, Exit: 10 * 155 = 1550, P&L = 50
    assert summary["total_pnl"] == 50.0
    # Avg return: 50 / 1500 = 3.33%
    assert summary["avg_return_pct"] == pytest.approx(3.333, abs=0.01)


def test_positions_from_snapshot(tmp_path: Path, monkeypatch):
    """Open positions count read from latest snapshot."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    from atlas.record.store import Store

    store = Store()
    _seed_snapshot(store._conn)
    store.close()

    conn = server._open_store_readonly(tmp_path / "atlas.sqlite")
    state = server.api_state(conn, {})
    conn.close()

    assert state["open_positions"] == 1


def test_store_connection_is_readonly(tmp_path: Path, monkeypatch):
    """The store connection opened by the server is read-only (URI mode)."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    from atlas.record.store import Store

    store = Store()
    store.close()

    conn = server._open_store_readonly(tmp_path / "atlas.sqlite")

    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        conn.execute("INSERT INTO runs (kind, started_at) VALUES (?,?)", ("test", "2026-09-08T12:00:00Z"))

    conn.close()


def test_server_refuses_non_localhost_bind():
    """The server must refuse to bind to anything other than 127.0.0.1."""
    with pytest.raises(ValueError, match="must bind to 127.0.0.1"):
        server.serve(host="0.0.0.0")


def test_api_state_query_day_parameter(tmp_path: Path, monkeypatch):
    """?day=YYYY-MM-DD loads that day's nightly run."""
    monkeypatch.setenv("ATLAS_HOME", str(tmp_path))
    from atlas.record.store import Store

    store = Store()
    detail_day1 = {"evaluated": 100, "filled": 1}
    detail_day2 = {"evaluated": 200, "filled": 2}
    _seed_nightly_run(store._conn, "2026-09-01", detail_day1)
    _seed_nightly_run(store._conn, "2026-09-02", detail_day2)
    store.close()

    conn = server._open_store_readonly(tmp_path / "atlas.sqlite")

    # No day param: latest
    state = server.api_state(conn, {})
    assert state["nightly_run"]["detail"]["filled"] == 2

    # Specific day
    state = server.api_state(conn, {"day": ["2026-09-01"]})
    assert state["nightly_run"]["detail"]["filled"] == 1

    conn.close()
