"""The M6 window generator (ivramp_windows.py) must reproduce the discovery windows QC ran on
(run 50538890180), so validation windows built by the same code follow the same rule."""
from pathlib import Path

import pandas as pd

from research_desk import build, ivramp_windows as W

QC = Path(__file__).resolve().parent.parent / "qc"


def _committed(name, var):
    ns = {}
    exec((QC / name).read_text(), ns)
    return list(ns[var])


def test_generator_reproduces_the_discovery_windows_exactly():
    # One reason to fail: the generator's events or controls differ from the committed discovery lists.
    disc = build.load_table(False, "every")
    ev, ct, skips = W.windows(disc, W.names_from(disc), "2024-01-02", "2025-06-30")
    assert ev == _committed("ev_iv_ramp_win_a.py", "EVENTS")
    assert ct == _committed("ev_iv_ramp_win_b.py", "CONTROLS")
    assert (len(ev), len(ct)) == (1465, 1197)


def test_names_are_frozen_from_discovery_not_from_the_window_table(tmp_path):
    # One reason to fail: names are re-selected on the table the windows come from.
    disc = build.load_table(False, "every")
    names = W.names_from(disc)
    other = disc.copy()
    other.loc[~other["symbol"].isin(names), "pre_avgvol20"] *= 1000  # would flip a re-selection
    out = W.write(other, disc, "2024-01-02", "2025-06-30", tmp_path / "w", "test")
    ns = {}
    exec((tmp_path / "w_a.py").read_text(), ns)
    assert {t.split(":")[0] for t in ns["EVENTS"]} <= set(names) and out["events"] == 1465


def test_validation_algorithm_reads_only_validation_windows_and_dates():
    # One reason to fail: ev_iv_ramp_val.py could pick up the discovery windows or discovery dates.
    from research_desk.qc import run_qc
    src = (QC / "ev_iv_ramp_val.py").read_text()
    assert set(run_qc.shared_imports(src)) == {"ev_iv_ramp_val_win_a", "ev_iv_ramp_val_win_b"}
    assert "self.set_start_date(2025, 5, 1)" in src and "self.set_end_date(2025, 12, 31)" in src
    assert "VAL = (date(2025, 7, 1), date(2025, 12, 31))" in src and "outside VAL" in src
    assert "2024, 1, 1" not in src
