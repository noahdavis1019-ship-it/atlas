"""The store: SQLite, facts only. Derived from Alpaca and rebuildable by resync.

Tables hold what Alpaca said, verbatim (raw JSON kept). No column here is a
metric. If you find yourself adding return_pct, stop and read rule 2.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional

from atlas import config
from atlas.execute.types import Account, Fill, Order, Position

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    order_id         TEXT PRIMARY KEY,
    client_order_id  TEXT,
    symbol           TEXT NOT NULL,
    side             TEXT NOT NULL CHECK (side IN ('buy','sell')),
    qty              REAL,
    notional         REAL,
    order_type       TEXT NOT NULL,
    time_in_force    TEXT NOT NULL,
    status           TEXT NOT NULL,
    submitted_at     TEXT NOT NULL,
    filled_qty       REAL NOT NULL,
    filled_avg_price REAL,
    raw              TEXT NOT NULL,
    seen_at          TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fills (
    activity_id  TEXT PRIMARY KEY,
    order_id     TEXT NOT NULL,
    symbol       TEXT NOT NULL,
    side         TEXT NOT NULL CHECK (side IN ('buy','sell')),
    qty          REAL NOT NULL CHECK (qty > 0),
    price        REAL NOT NULL CHECK (price > 0),
    filled_at    TEXT NOT NULL,
    raw          TEXT NOT NULL,
    seen_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS fills_symbol_time ON fills (symbol, filled_at);
CREATE TABLE IF NOT EXISTS snapshots (
    snapshot_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    taken_at        TEXT NOT NULL,
    equity          REAL NOT NULL,
    cash            REAL NOT NULL,
    spendable       REAL NOT NULL,
    daytrade_count  INTEGER NOT NULL,
    positions       TEXT NOT NULL,      -- JSON list of {symbol, qty, avg_entry_price}
    raw             TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    run_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    kind        TEXT NOT NULL,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    attempted   INTEGER NOT NULL DEFAULT 0,
    succeeded   INTEGER NOT NULL DEFAULT 0,
    skipped     INTEGER NOT NULL DEFAULT 0,
    detail      TEXT NOT NULL DEFAULT '{}'   -- JSON: reasons, drift, errors
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class Store:
    def __init__(self, path: Optional[Path] = None):
        home = config.atlas_home()
        home.mkdir(parents=True, exist_ok=True)
        self.path = path or (home / "atlas.sqlite")
        self._conn = sqlite3.connect(str(self.path))
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(SCHEMA)

    def close(self) -> None:
        self._conn.close()

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        try:
            yield self._conn
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise

    # ---- facts in ----------------------------------------------------------
    def upsert_order(self, o: Order) -> None:
        with self.tx() as c:
            c.execute(
                """INSERT INTO orders VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(order_id) DO UPDATE SET
                     status=excluded.status, filled_qty=excluded.filled_qty,
                     filled_avg_price=excluded.filled_avg_price, qty=excluded.qty,
                     raw=excluded.raw, seen_at=excluded.seen_at""",
                (o.order_id, o.client_order_id, o.symbol, o.side, o.qty, o.notional,
                 o.order_type, o.time_in_force, o.status, o.submitted_at, o.filled_qty,
                 o.filled_avg_price, json.dumps(o.raw, default=str), now_iso()),
            )

    def upsert_fill(self, f: Fill) -> bool:
        """Returns True if the fill was new."""
        with self.tx() as c:
            cur = c.execute(
                """INSERT OR IGNORE INTO fills VALUES (?,?,?,?,?,?,?,?,?)""",
                (f.activity_id, f.order_id, f.symbol, f.side, f.qty, f.price, f.filled_at,
                 json.dumps(f.raw, default=str), now_iso()),
            )
            return cur.rowcount == 1

    def add_snapshot(self, a: Account, positions: Iterable[Position], taken_at: Optional[str] = None) -> int:
        # H-1: Snapshot timestamp must come from the broker's clock (same lesson as U-4).
        # Rule 5: Admits broker-provided timestamp (ISO8601 UTC from broker.clock().timestamp);
        # rejects wall-clock (datetime.now()) which breaks "fills since snapshot" window when
        # fill timestamps (Alpaca) are compared against snapshot.taken_at (local machine).
        # On GitHub Actions runner (Q-6) this is a live risk: reconcile counts fills AFTER the
        # snapshot, so mismatched clocks cause false drift (fills stamped before snapshot but
        # actually after, or vice versa). Local-only bookkeeping (seen_at, started_at) stays
        # wall-clock; facts compared against Alpaca data use broker clock.
        pos = [{"symbol": p.symbol, "qty": p.qty, "avg_entry_price": p.avg_entry_price}
               for p in positions]
        timestamp = taken_at if taken_at is not None else now_iso()
        with self.tx() as c:
            cur = c.execute(
                "INSERT INTO snapshots (taken_at, equity, cash, spendable, daytrade_count, positions, raw) "
                "VALUES (?,?,?,?,?,?,?)",
                (timestamp, a.equity, a.cash, a.spendable, a.daytrade_count,
                 json.dumps(pos), json.dumps(a.raw, default=str)),
            )
            return int(cur.lastrowid)

    def start_run(self, kind: str) -> int:
        with self.tx() as c:
            cur = c.execute("INSERT INTO runs (kind, started_at) VALUES (?,?)", (kind, now_iso()))
            return int(cur.lastrowid)

    def finish_run(self, run_id: int, attempted: int, succeeded: int, skipped: int,
                   detail: Dict[str, Any]) -> None:
        with self.tx() as c:
            c.execute(
                "UPDATE runs SET finished_at=?, attempted=?, succeeded=?, skipped=?, detail=? WHERE run_id=?",
                (now_iso(), attempted, succeeded, skipped, json.dumps(detail, default=str), run_id),
            )

    # ---- facts out ---------------------------------------------------------
    def fills(self, symbol: Optional[str] = None) -> List[sqlite3.Row]:
        q = "SELECT * FROM fills"
        args: tuple = ()
        if symbol:
            q += " WHERE symbol=?"
            args = (symbol,)
        return list(self._conn.execute(q + " ORDER BY filled_at, activity_id", args))

    def orders(self) -> List[sqlite3.Row]:
        return list(self._conn.execute("SELECT * FROM orders ORDER BY submitted_at"))

    def last_snapshot(self) -> Optional[sqlite3.Row]:
        return self._conn.execute(
            "SELECT * FROM snapshots ORDER BY snapshot_id DESC LIMIT 1").fetchone()

    def runs(self, kind: Optional[str] = None, limit: int = 20) -> List[sqlite3.Row]:
        if kind:
            return list(self._conn.execute(
                "SELECT * FROM runs WHERE kind=? ORDER BY run_id DESC LIMIT ?", (kind, limit)))
        return list(self._conn.execute("SELECT * FROM runs ORDER BY run_id DESC LIMIT ?", (limit,)))

    def derived_positions(self) -> Dict[str, float]:
        """Σ signed fill qty per symbol. Zero-qty symbols omitted."""
        rows = self._conn.execute(
            "SELECT symbol, SUM(CASE side WHEN 'buy' THEN qty ELSE -qty END) AS q "
            "FROM fills GROUP BY symbol").fetchall()
        return {r["symbol"]: float(r["q"]) for r in rows if abs(r["q"]) > 1e-9}

    def counts(self) -> Dict[str, int]:
        c = self._conn
        return {
            "orders": c.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            "fills": c.execute("SELECT COUNT(*) FROM fills").fetchone()[0],
            "snapshots": c.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0],
            "runs": c.execute("SELECT COUNT(*) FROM runs").fetchone()[0],
        }
