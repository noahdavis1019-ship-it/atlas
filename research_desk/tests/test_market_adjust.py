"""SPY (market) adjustment: excess return = stock return - beta x SPY return over the same window."""
import numpy as np
import pandas as pd
import pytest

from research_desk import config, features as F, market, tree as T

NY = "America/New_York"


def _spy_day(day, start, step):
    t = pd.date_range(f"{day} 09:30", f"{day} 15:59", freq="1min", tz=NY)
    c = start + step * np.arange(1, len(t) + 1)
    o = np.r_[start, c[:-1]]
    return pd.DataFrame({"t": t, "o": o, "h": np.maximum(o, c), "l": np.minimum(o, c), "c": c, "v": 1e5})


def test_price_lookups_use_only_completed_bars():
    s = _spy_day("2024-03-05", 500.0, 0.01)
    assert market.price_before(s, pd.Timestamp("2024-03-05 09:30", tz=NY)) == pytest.approx(500.0)  # first open
    assert market.price_before(s, pd.Timestamp("2024-03-05 09:45", tz=NY)) == pytest.approx(500.15)  # 09:44 close
    assert market.last_close(s) == pytest.approx(500.0 + 0.01 * 390)


def test_excess_return_removes_beta_times_market():
    spy = _spy_day("2024-03-05", 500.0, 0.01)
    spy_daily = pd.Series([499.0, spy["c"].iloc[-1], 510.0, 512.0, 0, 0, 515.0],
                          index=pd.to_datetime(["2024-03-04", "2024-03-05", "2024-03-06", "2024-03-07",
                                                "2024-03-08", "2024-03-11", "2024-03-12"]))
    spy_open, spy_close = 500.0, spy["c"].iloc[-1]
    m = spy_close / spy_open - 1
    row = {"date": pd.Timestamp("2024-03-05"), "pre_beta": 1.5,
           "_t_open": pd.Timestamp("2024-03-05 09:30", tz=NY),
           "out_open_eod": 1.5 * m + 0.004, "out_open_d1": 0.02}
    x = market.excess(row, spy, spy_daily)
    assert x["xout_open_eod"] == pytest.approx(0.004)
    assert x["xout_open_d1"] == pytest.approx(0.02 - 1.5 * (510.0 / spy_open - 1))


def test_beta_is_clipped_and_defaults_to_one():
    assert market.beta_used(np.nan) == 1.0
    assert market.beta_used(9.0) == 3.0
    assert market.beta_used(-1.0) == 0.0


def test_daily_context_beta_uses_prior_sessions_only():
    dates = pd.bdate_range("2023-01-02", periods=200)
    rng = np.random.default_rng(0)
    r = rng.normal(0, 0.01, 200)
    spy = pd.Series(400 * np.cumprod(1 + r), index=dates)
    stock = 100 * np.cumprod(1 + 2 * r)
    d = pd.DataFrame({"symbol": "AAA", "date": dates, "o": stock, "h": stock, "l": stock, "c": stock, "v": 1e6})
    ctx = F.daily_context(d, spy_close=spy)
    assert ctx["pre_beta"].iloc[-1] == pytest.approx(2.0, abs=0.05)
    d2 = d.copy()
    d2.loc[199, "c"] = 1.0  # change the event day itself: pre_beta must not move
    assert F.daily_context(d2, spy_close=spy)["pre_beta"].iloc[-1] == pytest.approx(ctx["pre_beta"].iloc[-1])


def test_tree_scores_excess_when_present():
    n = 60
    df = pd.DataFrame({"symbol": "A", "date": pd.date_range("2024-01-01", periods=n), "gap_pct": 0.04, "gap_dir": 1,
                       "out_open_eod": 0.01, "xout_open_eod": -0.002})
    r = T.net_returns(df, "long", "open", "eod")
    assert r.mean() == pytest.approx(-0.002 - config.COST_BPS / 1e4)
    raw = T.net_returns(df, "long", "open", "eod", adjusted=False)
    assert raw.mean() == pytest.approx(0.01 - config.COST_BPS / 1e4)
