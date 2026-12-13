"""inspect-open prints the first regular minutes of flagged events into the CI log, so a lane
can tell a bad opening print from a real flush (minute files live only in the CI cache)."""
from __future__ import annotations

import pandas as pd

from research_desk import build, cli


def _minutes(home, sym, day):
    t = pd.date_range(f"{day} 09:28", periods=6, freq="1min", tz="America/New_York").tz_convert("UTC")
    m = pd.DataFrame({"t": t, "o": [10, 10, 12, 10.1, 10.2, 10.3], "h": 12, "l": 10, "c": 10.1,
                      "v": [5, 5, 100, 900, 800, 700], "vw": [10, 10, 10.05, 10.1, 10.2, 10.3]})
    p = build.minute_path(home, sym, day)
    p.parent.mkdir(parents=True)
    m.to_csv(p, index=False, compression="gzip")


def test_inspect_open_prints_first_minutes_and_missing(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("RD_HOME", str(tmp_path))
    _minutes(tmp_path, "AAA", "2025-04-17")
    lst = tmp_path / "list.txt"
    lst.write_text("# comment\nAAA,2025-04-17\nBBB,2025-04-17\n")
    assert cli.main(["inspect-open", "--file", str(lst), "--minutes", "3"]) == 0
    out = capsys.readouterr().out
    assert "AAA 2025-04-17" in out and "09:30" in out and "09:32" in out and "09:33" not in out
    assert "09:28" not in out.split("AAA 2025-04-17")[1].split("last premarket")[0]
    assert "last premarket 09:29" in out
    assert "BBB 2025-04-17: no minute file" in out
