import json

from research_desk import learnings as L


def _node(i, status, d, v=None, h=None, filt="True"):
    w = lambda x: {"node": {"mean_bps": x[0], "t_day": x[1], "n": x[2]}} if x else {}
    return {"id": i, "status": status, "side": "long", "hold": "d5", "decision": "dopen",
            "filter": filt, "results": {"discovery": w(d), "validation": w(v), "holdout": w(h)}}


def test_sorts_nodes_into_worked_failed_and_dead(tmp_path):
    p = tmp_path / "bias_nodes.json"
    p.write_text(json.dumps([
        _node("A", "holdout_pass", (100, 4, 900), (120, 1.5, 300), (80, 1.7, 400), "gap_dir > 0"),
        _node("B", "failed_validation", (60, 2.5, 500), (-10, -0.3, 90)),
        _node("C", "pruned", (-40, -3, 800)),
    ]))
    md = L.render({"bias": p})
    worked, failed = md.split("## Failed")[0], md.split("## Failed")[1]
    assert "A" in worked and "gap_dir > 0" in worked and "+80" in worked
    assert "B" in failed.split("## ")[0]
    assert "C" in md.split("## Dead ends")[1]


def test_hand_written_qc_verdicts_are_appended_unchanged(tmp_path, monkeypatch):
    from research_desk import config
    monkeypatch.setattr(config, "PKG_DIR", tmp_path)
    p = tmp_path / "bias_nodes.json"
    p.write_text(json.dumps([_node("A", "holdout_pass", (100, 4, 900), (120, 1.5, 300), (80, 1.7, 400))]))
    assert "QuantConnect verdicts" not in L.render({"bias": p})  # no file: nothing appended
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / L.QC_VERDICTS).write_text("## QuantConnect verdicts\n\nRSI(2): passes, regime-concentrated\n")
    md = L.render({"bias": p})
    assert md.rstrip().endswith("RSI(2): passes, regime-concentrated")
    assert md.index("## Dead ends") < md.index("## QuantConnect verdicts")
