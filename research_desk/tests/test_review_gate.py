"""Risk review gate (DESK.md): a promising node waits for the head of desk's approval before
it spends validation; a parked node never does. No network."""
from __future__ import annotations

import pandas as pd
import pytest

from research_desk import cli, tree as T
from research_desk.tests.test_research_desk import _table


def _promising():
    tree = {"nodes": []}
    T.add_node(tree, id="R", filter="True", side="long", decision="open", hold="eod", rationale="r")
    T.evaluate(tree, _table(), "discovery")
    assert tree["nodes"][0]["status"] == "promising"
    return tree


VAL = lambda: _table().assign(date=pd.bdate_range("2025-07-01", periods=80))


def test_validation_waits_for_review():
    tree = _promising()
    c = T.evaluate(tree, VAL(), "validation")
    assert c["skipped"] == {"awaiting_review": 1} and tree["nodes"][0]["status"] == "promising"
    T.approve(tree, "R", note="reason ok, not a duplicate")
    T.evaluate(tree, VAL(), "validation")
    assert tree["nodes"][0]["status"] == "validated"
    assert tree["nodes"][0]["review"]["decision"] == "approved"


def test_parked_node_keeps_its_reason_and_never_validates():
    tree = _promising()
    T.park(tree, "R", reason="illiquid: no borrow data")
    T.evaluate(tree, VAL(), "validation")
    n = tree["nodes"][0]
    assert n["status"] == "parked" and n["review"]["reason"] == "illiquid: no borrow data"
    assert "validation" not in n["results"]
    with pytest.raises(T.TreeError):
        T.approve(tree, "R")  # a parked idea comes back as a new node, not by flipping it


def test_review_does_not_change_the_spec_hash():
    tree = _promising()
    h = T.spec_hash(tree["nodes"][0])
    T.approve(tree, "R")
    assert T.spec_hash(tree["nodes"][0]) == h


def test_cli_review(tmp_path, monkeypatch):
    p = tmp_path / "nodes.json"
    T.save(_promising(), p)
    monkeypatch.setattr(cli, "_tree_path", lambda stage: p)
    assert cli.main(["review", "R", "--approve", "--note", "ok"]) == 0
    assert T.load(p)["nodes"][0]["review"]["decision"] == "approved"


def test_rescoring_unchanged_discovery_keeps_its_date():
    """Intraday desk 2026-12-18: a nightly re-run re-stamped every node's evaluated date even
    when nothing changed, which reads as an edit to an evaluated node."""
    from datetime import date
    tree = {"nodes": []}
    T.add_node(tree, id="R", filter="True", side="long", decision="open", hold="eod", rationale="r")
    T.evaluate(tree, _table(), "discovery", today=date(2026, 12, 1))
    T.evaluate(tree, _table(), "discovery", today=date(2026, 12, 18))
    assert tree["nodes"][0]["results"]["discovery"]["evaluated"] == "2026-12-01"
