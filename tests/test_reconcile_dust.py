"""Dust positions: Alpaca reported COIN and SRE at qty 1e-09 after full sells (rounding left
by fractional fills). Every scheduled Atlas Nightly since 2026-12-08 failed on them as
position_missing_locally. A broker qty within QTY_TOL of zero is zero: reported as dust,
not drift. A real share count that is missing locally still drifts."""
from __future__ import annotations

from atlas.execute.broker import FakeBroker
from atlas.execute.types import Position
from atlas.record.reconcile import reconcile, sync
from atlas.record.store import Store


class DustBroker(FakeBroker):
    def __init__(self, extra):
        super().__init__()
        self.extra = extra

    def positions(self):
        return list(super().positions()) + [Position(s, q, 100.0, 0.0, 0.0) for s, q in self.extra.items()]


def test_dust_positions_are_not_drift(tmp_path):
    store = Store(tmp_path / "t.sqlite")
    b = DustBroker({"COIN": 1e-09, "SRE": 1e-09})
    sync(store, b)
    r = reconcile(store, b)
    assert r.ok, r.text()
    assert r.facts["dust_broker"] == {"COIN": 1e-09, "SRE": 1e-09}


def test_real_position_missing_locally_still_drifts(tmp_path):
    store = Store(tmp_path / "t.sqlite")
    b = DustBroker({"COIN": 0.5})
    sync(store, b)
    r = reconcile(store, b)
    assert not r.ok
    assert [(d.kind, d.symbol) for d in r.drift] == [("position_missing_locally", "COIN")]
