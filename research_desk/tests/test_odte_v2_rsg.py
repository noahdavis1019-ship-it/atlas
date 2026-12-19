"""0DTE v2 RS-G (SPY, 14:00): wing rule and the item-6 GEX snapshot, without QC."""
from __future__ import annotations

from datetime import date

import pytest

from research_desk import market_levels as ml
from research_desk.qc import odte_v2_rsg as g


def test_ifly_wings_at_1pct_and_refused_when_the_chain_is_thin():
    ks = [float(k) for k in range(480, 521)]
    assert g.ifly_pct(ks, 500.2) == [(-1, "C", 500.0), (-1, "P", 500.0), (1, "C", 505.0), (1, "P", 495.0)]
    assert g.ifly_pct([498.0, 499.0, 500.0, 501.0, 502.0], 500.0) is None


def _rows(today, prev, und=500.0, oi_c=1000, oi_p=1000, bump=1.0):
    out = []
    for k in range(490, 511):
        for right, oi in (("C", oi_c), ("P", oi_p)):
            exp = today
            t = (exp - prev).days / 365.0
            out.append({"right": right, "strike": float(k), "expiry": exp, "iv": 0.15, "oi": oi,
                        "qc_gamma": ml.bs_gamma(und, float(k), t, 0.15) * bump, "und": und})
    return out


def test_snapshot_gex_uses_the_prior_trading_day_for_t_and_flags_a_mismatch():
    today, prev = date(2024, 1, 3), date(2024, 1, 2)
    gex, q, n = g.snapshot_gex(_rows(today, prev, oi_c=2000, oi_p=1000), today, prev)
    assert n == 42 and gex > 0 and q == pytest.approx(0.0, abs=1e-12)
    # QC's gamma 5% off our convention: the session is flagged (> 2%)
    _, q2, _ = g.snapshot_gex(_rows(today, prev, bump=1.05), today, prev)
    assert q2 > ml.GAMMA_FLAG
    # a wrong prior day (t from two days back) also shows up as a mismatch
    _, q3, _ = g.snapshot_gex(_rows(today, prev), today, date(2023, 12, 29))
    assert q3 > ml.GAMMA_FLAG


def test_snapshot_gex_sign_follows_call_vs_put_open_interest():
    today, prev = date(2024, 1, 3), date(2024, 1, 2)
    assert g.snapshot_gex(_rows(today, prev, oi_c=500, oi_p=2000), today, prev)[0] < 0
