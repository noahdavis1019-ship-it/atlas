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
