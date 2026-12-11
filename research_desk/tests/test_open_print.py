"""A bad first print (TER 2025-01-30 open 102 then +12.6%; VRSK 2025-02-26 264 then +9%)
makes a fake gap and a fake fade profit. The open is repaired from the first minute's VWAP."""
from __future__ import annotations

import numpy as np
import pandas as pd

from research_desk import config, features as F
from research_desk.alpaca import NY


def _reg(o0, vw0):
    t = pd.date_range("2025-01-30 09:30", periods=60, freq="1min", tz=NY)
    px = np.full(60, vw0)
    df = pd.DataFrame({"t": t, "o": px, "h": px * 1.001, "l": px * 0.999, "c": px, "v": 1000.0, "vw": px})
    df.loc[0, "o"], df.loc[0, "l"] = o0, min(o0, vw0 * 0.999)
    return df


def test_bad_first_print_replaced_by_first_minute_vwap():
    assert F.robust_open(_reg(102.0, 110.0)) == 110.0


def test_normal_open_kept():
    assert F.robust_open(_reg(109.0, 110.0)) == 109.0  # 0.9% away: a real fast open


def test_repair_event_recomputes_gap_and_drops_fake_gaps():
    e = pd.Series({"prev_c": 122.05, "open": 102.0, "gap_pct": 102 / 122.05 - 1, "gap_dir": -1})
    out = F.repair_open(e, _reg(102.0, 115.0))
    assert out["repaired"] and out["open"] == 115.0
    assert abs(out["gap_pct"] - (115 / 122.05 - 1)) < 1e-9 and out["gap_dir"] == -1 and out["still_gap"]
    e2 = pd.Series({"prev_c": 100.0, "open": 95.0, "gap_pct": -0.05, "gap_dir": -1})
    out2 = F.repair_open(e2, _reg(95.0, 99.0))
    assert out2["repaired"] and not out2["still_gap"]  # -1% after repair: not a 3% gap
    out3 = F.repair_open(e2, _reg(95.0, 95.2))
    assert not out3["repaired"] and out3["open"] == 95.0
