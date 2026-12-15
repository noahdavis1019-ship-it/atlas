"""Run 49598250336 died on a truncated hourly cache file (EOFError: compressed file ended
before the end-of-stream marker), left by run 49597251529 cancelled mid-write. A corrupt
cache file is dropped and fetched again; writes go to a temp file first. No network."""
from __future__ import annotations

from datetime import date

import pandas as pd

from research_desk import build, config
from research_desk.tests.test_daily_backfill import C


def _truncate(p, frame):
    frame.to_csv(p, index=False, compression="gzip")
    b = p.read_bytes()
    p.write_bytes(b[: len(b) // 2])


def test_truncated_hourly_file_is_refetched(tmp_path):
    d = tmp_path / build.HOURLY_DIR
    d.mkdir()
    _truncate(d / "AAA.csv.gz", pd.DataFrame({"t": pd.date_range("2024-01-02", periods=500, freq="h", tz="UTC"),
                                              "o": 1.0, "c": 1.0}))
    c = C()
    counts = build.update_hourly(c, ["AAA"], tmp_path, date(2024, 1, 10))
    assert counts["succeeded"] == 1
    assert c.calls[0][1] == config.WARMUP_START
    assert len(pd.read_csv(d / "AAA.csv.gz")) > 0


def test_truncated_daily_file_means_full_history(tmp_path):
    old = pd.DataFrame({"symbol": "AAA", "date": pd.bdate_range("2023-01-03", "2024-06-03"),
                        "o": 1, "h": 1, "l": 1, "c": 1, "v": 1, "vw": 1, "n": 1})
    _truncate(tmp_path / build.DAILY_FILE, old)
    (tmp_path / build.DAILY_COMPLETE).write_text('["AAA"]')
    c = C()
    build.update_daily(c, ["AAA"], tmp_path, date(2024, 6, 10))
    assert c.calls[0][1] == config.WARMUP_START  # the marker is meaningless without the file


def test_truncated_hourly_reads_as_missing(tmp_path):
    d = tmp_path / build.HOURLY_DIR
    d.mkdir()
    _truncate(d / "AAA.csv.gz", pd.DataFrame({"t": pd.date_range("2024-01-02", periods=500, freq="h", tz="UTC"),
                                              "c": 1.0}))
    assert build.load_hourly(tmp_path, "AAA").empty
