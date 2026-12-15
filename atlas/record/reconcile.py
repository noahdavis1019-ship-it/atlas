"""Sync facts from the broker and reconcile derived state against it.

sync()      pull orders + fills since what we have; take a snapshot.
reconcile() compare derived positions / orders / cash to the broker; report drift.
resync()    rebuild the store from the broker from scratch (the wipe recovery path).

Every function returns a Report with attempted / succeeded / skipped and reasons
(rule 6), and records a run in the store.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from atlas.execute.broker import Broker
from atlas.record.store import Store

QTY_TOL = 1e-6      # fractional shares are quoted to 9 dp by Alpaca; 1e-6 is far below one billionth of a share rounding
CASH_TOL = 0.01     # one cent; anything larger is a fact we don't know about


@dataclass
class Drift:
    kind: str           # position_qty | position_missing_locally | position_missing_at_broker | order_missing_locally | cash
    symbol: Optional[str]
    local: Any
    broker: Any
    detail: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {"kind": self.kind, "symbol": self.symbol, "local": self.local,
                "broker": self.broker, "detail": self.detail}


@dataclass
class Report:
    kind: str
    attempted: int = 0
    succeeded: int = 0
    skipped: int = 0
    reasons: List[str] = field(default_factory=list)
    drift: List[Drift] = field(default_factory=list)
    facts: Dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.drift and not any(r.startswith("error:") for r in self.reasons)

    def as_dict(self) -> Dict[str, Any]:
        return {"kind": self.kind, "attempted": self.attempted, "succeeded": self.succeeded,
                "skipped": self.skipped, "reasons": self.reasons,
                "drift": [d.as_dict() for d in self.drift], "facts": self.facts}

    def text(self) -> str:
        lines = [f"[{self.kind}] attempted={self.attempted} succeeded={self.succeeded} skipped={self.skipped}"]
        for k, v in self.facts.items():
            lines.append(f"  {k}: {v}")
        for r in self.reasons:
            lines.append(f"  - {r}")
        if self.drift:
            lines.append(f"  DRIFT ({len(self.drift)}):")
            for d in self.drift:
                lines.append(f"    {d.kind} {d.symbol or ''} local={d.local} broker={d.broker} {d.detail}".rstrip())
        else:
            lines.append("  drift: 0")
        return "\n".join(lines)


def pull_facts(store: Store, broker: Broker, rep: Optional[Report] = None) -> Report:
    """Upsert every order and fill the broker knows. No snapshot."""
    rep = rep or Report("pull_facts")
    orders = broker.orders(status="all")
    fills = broker.fills()
    rep.attempted += len(orders) + len(fills)
    new_fills = 0
    for o in orders:
        store.upsert_order(o)
        rep.succeeded += 1
    for f in fills:
        if store.upsert_fill(f):
            new_fills += 1
        rep.succeeded += 1
    rep.facts.update(orders_seen=len(orders), fills_seen=len(fills), fills_new=new_fills)
    return rep


def snapshot(store: Store, broker: Broker, rep: Optional[Report] = None) -> Report:
    """Record account + positions as the broker reports them right now."""
    from zoneinfo import ZoneInfo
    rep = rep or Report("snapshot")
    rep.attempted += 1
    acct = broker.account()
    positions = broker.positions()
    # K-1: SNAPSHOT TIMESTAMP STORED IN UTC (Rule 5).
    # Admits: broker.clock().timestamp in any timezone (UTC, ET, etc.).
    # Rejects: storing non-UTC offsets (-04:00, -05:00) in the database.
    # Why: GLOSSARY rule "timestamps stored UTC, displayed ET"; comparison at reconcile.py:165
    # must work across mixed offsets. The .replace("+00:00","Z") used before K-1 only handled
    # UTC and left ET offsets intact, causing string comparison of "19:01:41Z" > "19:13:37-04:00"
    # to incorrectly sort a pre-snapshot fill after the snapshot (Actions run 35796330928, $10.00).
    taken_at = broker.clock().timestamp.astimezone(ZoneInfo("UTC")).isoformat().replace("+00:00", "Z")
    sid = store.add_snapshot(acct, positions, taken_at=taken_at)
    rep.succeeded += 1
    rep.facts.update(snapshot_id=sid, cash=acct.cash, equity=acct.equity, spendable=acct.spendable,
                     daytrade_count=acct.daytrade_count, positions=len(positions))
    return rep


def sync(store: Store, broker: Broker) -> Report:
    """pull_facts, then snapshot. Recorded as one run."""
    rep = Report("sync")
    run_id = store.start_run("sync")
    try:
        pull_facts(store, broker, rep)
        snapshot(store, broker, rep)
    except Exception as e:  # noqa: BLE001 — recorded, not swallowed
        rep.reasons.append(f"error: {type(e).__name__}: {e}")
    finally:
        store.finish_run(run_id, rep.attempted, rep.succeeded, rep.skipped, rep.as_dict())
    return rep


def reconcile(store: Store, broker: Broker) -> Report:
    """Compare derived state to the broker. Does not write facts (call sync first)."""
    rep = Report("reconcile")
    run_id = store.start_run("reconcile")
    try:
        # 1. positions
        rep.attempted += 1
        local = store.derived_positions()
        broker_all = {p.symbol: p.qty for p in broker.positions()}
        # Dust: Alpaca kept COIN and SRE at qty 1e-09 after full sells (fractional rounding);
        # every Atlas Nightly from 2026-12-08 failed on them. Within QTY_TOL of zero is zero:
        # reported under facts, not drift. Local positions are already zero-filtered.
        broker_pos = {s: q for s, q in broker_all.items() if abs(q) > QTY_TOL}
        dust = {s: q for s, q in broker_all.items() if abs(q) <= QTY_TOL}
        if dust:
            rep.facts["dust_broker"] = dust
            rep.reasons.append(f"dust: {len(dust)} broker position(s) within {QTY_TOL} of zero, treated as zero")
        for sym, q in broker_pos.items():
            if sym not in local:
                rep.drift.append(Drift("position_missing_locally", sym, None, q))
            elif abs(local[sym] - q) > QTY_TOL:
                rep.drift.append(Drift("position_qty", sym, local[sym], q))
        for sym, q in local.items():
            if sym not in broker_pos:
                rep.drift.append(Drift("position_missing_at_broker", sym, q, None))
        rep.facts["positions_local"] = len(local)
        rep.facts["positions_broker"] = len(broker_pos)
        rep.succeeded += 1

        # 2. orders
        rep.attempted += 1
        local_ids = {r["order_id"] for r in store.orders()}
        broker_orders = broker.orders(status="all")
        for o in broker_orders:
            if o.order_id not in local_ids:
                rep.drift.append(Drift("order_missing_locally", o.symbol, None, o.order_id,
                                       f"status={o.status} side={o.side}"))
        rep.facts["orders_local"] = len(local_ids)
        rep.facts["orders_broker"] = len(broker_orders)
        rep.succeeded += 1

        # 3. cash: previous snapshot cash, moved by fills since, must equal broker cash now
        rep.attempted += 1
        snap = store.last_snapshot()
        acct = broker.account()
        rep.facts["cash_broker"] = acct.cash
        if snap is None:
            rep.skipped += 1
            rep.reasons.append("cash: skipped — no prior snapshot to derive from (first run)")
        else:
            # K-1: COMPARE TIMESTAMPS AS DATETIME OBJECTS (Rule 5).
            # Admits: ISO8601 timestamps with any offset (Z, +00:00, -04:00, -05:00).
            # Rejects: string comparison of mixed-offset timestamps.
            # Why: string comparison "19:01:41Z" > "19:13:37-04:00" is lexically true but
            # chronologically false (Z sorts after - in ASCII). This caused a fill 12 minutes
            # BEFORE the snapshot to be counted as AFTER (Actions run 35796330928, $10.00).
            # Parse both sides as timezone-aware datetime, compare chronologically.
            since = datetime.fromisoformat(snap["taken_at"].replace("Z", "+00:00"))
            moved = 0.0
            n = 0
            for f in store.fills():
                filled_at = datetime.fromisoformat(f["filled_at"].replace("Z", "+00:00"))
                if filled_at > since:
                    # Options cost premium × multiplier (typically 100); stocks cost price × qty
                    # Option symbols contain digits (e.g. AAPL260909C00315000); stock symbols don't (e.g. AAPL)
                    multiplier = 100 if any(c.isdigit() for c in f["symbol"]) else 1
                    moved += f["qty"] * f["price"] * multiplier * (1 if f["side"] == "sell" else -1)
                    n += 1
            derived = snap["cash"] + moved
            rep.facts["cash_derived"] = round(derived, 2)
            rep.facts["fills_since_snapshot"] = n
            if abs(derived - acct.cash) > CASH_TOL:
                rep.drift.append(Drift("cash", None, round(derived, 2), acct.cash,
                                       f"snapshot {snap['snapshot_id']} at {snap['taken_at']} + {n} fills"))
            rep.succeeded += 1
    except Exception as e:  # noqa: BLE001
        rep.reasons.append(f"error: {type(e).__name__}: {e}")
    finally:
        store.finish_run(run_id, rep.attempted, rep.succeeded, rep.skipped, rep.as_dict())
    return rep


def resync(store: Store, broker: Broker) -> Report:
    """Rebuild from the broker. Identical to sync — the store is idempotent on
    facts — but named separately so a wipe recovery is visible in `runs`."""
    rep = sync(store, broker)
    rep.kind = "resync"
    return rep
