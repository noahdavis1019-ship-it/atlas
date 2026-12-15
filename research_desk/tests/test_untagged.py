"""untagged --min-gap / --per-month: the catalyst lane wants big gaps spread across months,
not the 40 largest (which bunch on a few crash dates)."""
from __future__ import annotations

import pandas as pd

from research_desk import cli


def test_min_gap_and_per_month(monkeypatch, capsys):
    rows = [("A", "2024-01-05", 0.20), ("B", "2024-01-08", 0.15), ("C", "2024-01-09", 0.12),
            ("D", "2024-02-02", 0.06), ("E", "2024-02-05", 0.035), ("F", "2024-03-01", -0.09)]
    df = pd.DataFrame(rows, columns=["symbol", "date", "gap_pct"]).assign(
        date=lambda x: pd.to_datetime(x["date"]), web_cat="unchecked")
    monkeypatch.setattr(cli, "_table", lambda full, stage="entry": df)
    assert cli.main(["untagged", "--n", "10", "--min-gap", "0.05", "--per-month", "2"]) == 0
    out = capsys.readouterr().out
    listed = [l.split(",")[0] for l in out.splitlines() if l.count(",") == 2]
    assert listed == ["A", "B", "D", "F"]  # C: month cap; E: under 5%


def test_random_sample_by_gap_direction(monkeypatch, capsys):
    # Catalyst lane (2026-12-15): tags of the largest gaps skew big (median 10.6% vs 4.3%),
    # so web_cat children would measure the tagging sample. A seeded random draw of gap-ups
    # from the bias table looks like the node.
    rng = list(range(200))
    df = pd.DataFrame({"symbol": [f"S{i}" for i in rng],
                       "date": pd.bdate_range("2024-01-02", periods=200),
                       "gap_pct": [(0.03 + i / 1000) * (1 if i % 2 else -1) for i in rng],
                       "web_cat": "unchecked"})
    seen = {}
    monkeypatch.setattr(cli, "_table", lambda full, stage="entry": seen.setdefault("stage", stage) and df)
    argv = ["untagged", "--stage", "bias", "--gap-dir", "up", "--sample", "20", "--seed", "7"]
    assert cli.main(argv) == 0
    a = [l for l in capsys.readouterr().out.splitlines() if l.count(",") == 2]
    assert seen["stage"] == "bias"
    assert len(a) == 20 and all(",+" in l for l in a)
    big = sorted(df[df["gap_pct"] > 0]["gap_pct"])[-20:]
    assert sorted(float(l.split(",")[2].rstrip("%")) / 100 for l in a) != [round(g, 3) for g in big]
    assert cli.main(argv) == 0
    b = [l for l in capsys.readouterr().out.splitlines() if l.count(",") == 2]
    assert a == b  # same seed, same draw
