"""Scalp stage table (scalp.py): features from bars closed by T, entry at T's bar open,
exits at T+h's bar open or the last regular close. No network."""
from __future__ import annotations

import numpy as np
import pandas as pd

from research_desk import scalp


def _minutes(days=8, seed=0, drift=0.0):
    rng = np.random.default_rng(seed)
    rows, px = [], 100.0
    for d in pd.bdate_range("2024-03-04", periods=days):
        for k in range(-30, 390):  # half an hour of premarket, then the regular session
            t = pd.Timestamp(d.date()).tz_localize("America/New_York") + pd.Timedelta(minutes=570 + k)
            o = px
            px = px * (1 + drift + rng.normal(0, 0.0005))
            rows.append({"t": t, "o": o, "h": max(o, px) * 1.0002, "l": min(o, px) * 0.9998, "c": px,
                         "v": 1000 + k % 7})
    return pd.DataFrame(rows)


def test_entry_exit_and_features_use_only_the_past():
    m = _minutes()
    tab = scalp.symbol_rows("AAA", m)
    reg = scalp.regular(m)
    row = tab[(tab["decision"] == "t1000")].iloc[-1]
    day = reg[reg["date"] == row["date"]].set_index("k")
    entry = day.loc[30, "o"]
    assert np.isclose(row["out_t1000_m15"], day.loc[45, "o"] / entry - 1)
    assert np.isclose(row["out_t1000_eod"], day.loc[389, "c"] / entry - 1)
    assert np.isclose(row["sc_ret_open"], day.loc[29, "c"] / day.loc[0, "o"] - 1)
    assert row["gap_dir"] == np.sign(row["sc_ret_open"])
    # changing every bar from 10:00 on leaves the features alone
    m2 = m.copy()
    tt = pd.to_datetime(m2["t"])
    later = (tt.dt.normalize().dt.tz_localize(None) == row["date"]) & (tt.dt.hour * 60 + tt.dt.minute >= 600)
    m2.loc[later, ["o", "h", "l", "c"]] *= 1.5
    m2.loc[later, "v"] *= 9
    row2 = scalp.symbol_rows("AAA", m2).query("decision == 't1000'").iloc[-1]
    feats = [c for c in tab.columns if c.startswith("sc_")]
    assert np.allclose(row[feats].astype(float), row2[feats].astype(float), equal_nan=True)


def test_no_hold_runs_past_the_close():
    assert scalp.HOLDS["t1530"] == ("m15", "eod")
    assert all(scalp.DECISIONS[d] + scalp.HOLD_MIN[h] < 390 for d, hs in scalp.HOLDS.items()
               for h in hs if h != "eod")


def test_table_adds_spy_move_and_seeds_cover_every_decision():
    tab = scalp.build_scalp_table({"SPY": _minutes(seed=1), "AAA": _minutes(seed=2)})
    a = tab[tab["symbol"] == "AAA"]
    s = tab[tab["symbol"] == "SPY"].set_index(["date", "decision"])["sc_ret_open"]
    j = a.set_index(["date", "decision"])["sc_spy_ret_open"]
    assert np.allclose(j, s.loc[j.index])
    ids = {x["id"] for x in scalp.seeds()}
    assert {f"S-{d}-eod" for d in scalp.DECISIONS} <= ids


NEW_FEATURES = ("sc_or15_pos", "sc_or30_pos", "sc_or15_break_atr", "sc_rsi14", "sc_rsi14_5m",
                "sc_ema9_21_atr", "sc_ret_5", "sc_ret_15", "sc_bb_z", "sc_rv_ratio", "sc_vol_spike",
                "sc_up_frac_10", "sc_prev_hi_atr", "sc_prev_lo_atr", "sc_prev_close_atr",
                "sc_gap_filled", "sc_pm_ret", "sc_pm_relvol", "sc_prev_range_atr", "sc_nr7",
                "sc_ret_5d", "sc_hi20_atr", "sc_rs_spy", "sc_qqq_ret_open", "sc_dom",
                "sc_month_end", "sc_opex")


def test_wider_feature_set_present_and_consistent():
    tab = scalp.build_scalp_table({"SPY": _minutes(days=30, seed=1), "QQQ": _minutes(days=30, seed=3),
                                   "AAA": _minutes(days=30, seed=2)})
    missing = [f for f in NEW_FEATURES if f not in tab.columns]
    assert not missing, missing
    a = tab[(tab["symbol"] == "AAA")].dropna(subset=["sc_rs_spy"])
    assert np.allclose(a["sc_rs_spy"], a["sc_ret_open"] - a["sc_spy_ret_open"])
    late = tab[(tab["symbol"] == "AAA") & (tab["decision"] == "t1400")].iloc[-1]
    assert 0 <= late["sc_or30_pos"] or np.isnan(late["sc_or30_pos"])
    assert 0 <= late["sc_rsi14"] <= 100
    assert np.isfinite(late["sc_pm_ret"])  # the synthetic data has 30 premarket minutes
    # the opening range does not exist yet at 09:45 for the 30-minute range
    assert tab.query("decision == 't0945'")["sc_or30_pos"].isna().all()


def test_opex_and_month_end_flags():
    assert scalp.is_opex(pd.Timestamp("2024-03-15")) and not scalp.is_opex(pd.Timestamp("2024-03-08"))
    days = list(pd.bdate_range("2024-03-01", "2024-04-05"))
    me = scalp.month_end_flags(days)
    assert me[days.index(pd.Timestamp("2024-03-29"))] == 1 and me[days.index(pd.Timestamp("2024-03-28"))] == 1
    assert me[days.index(pd.Timestamp("2024-03-27"))] == 0


def _three(days=70):
    return {"SPY": _minutes(days=days, seed=1), "QQQ": _minutes(days=days, seed=3),
            "IWM": _minutes(days=days, seed=4), "AAA": _minutes(days=days, seed=2)}


def test_at_least_100_signals_with_sane_ranges():
    tab = scalp.build_scalp_table(_three())
    feats = [c for c in tab.columns if c.startswith("sc_")]
    assert len(feats) >= 100, len(feats)
    late = tab[tab["decision"] == "t1400"]
    for col, lo, hi in (("sc_stoch14", 0, 100), ("sc_breadth", 0, 1), ("sc_time_above_vwap", 0, 1),
                        ("sc_trend_r2", 0, 1), ("sc_xs_rank_ret_open", 0, 1), ("sc_hist_cont_prob", 0, 1)):
        v = late[col].dropna()
        assert len(v) and v.between(lo, hi).all(), col
    # signals that need 50+ days exist by the end of 70 days
    assert late.groupby("symbol")["sc_sma50d_atr"].last().notna().all()


def test_cross_name_and_history_signals_use_only_the_past():
    mins = _three()
    tab = scalp.build_scalp_table(mins)
    last = tab["date"].max()
    key = (tab["symbol"] == "AAA") & (tab["date"] == last) & (tab["decision"] == "t1000")
    before = tab.loc[key].iloc[0]
    changed = {}
    for s, m in mins.items():  # every name's bars from 10:00 on the last day go wild
        m2 = m.copy()
        tt = pd.to_datetime(m2["t"])
        later = (tt.dt.normalize().dt.tz_localize(None) == last) & (tt.dt.hour * 60 + tt.dt.minute >= 600)
        m2.loc[later, ["o", "h", "l", "c"]] *= 1.3
        m2.loc[later, "v"] *= 7
        changed[s] = m2
    tab2 = scalp.build_scalp_table(changed)
    after = tab2.loc[(tab2["symbol"] == "AAA") & (tab2["date"] == last) & (tab2["decision"] == "t1000")].iloc[0]
    feats = [c for c in tab.columns if c.startswith("sc_")]
    bad = [f for f in feats if not np.allclose(float(before[f]), float(after[f]), equal_nan=True)]
    assert not bad, bad


def _sector_set(days=12):
    return {"SPY": _minutes(days=days, seed=1), "AAPL": _minutes(days=days, seed=5),
            "XLK": _minutes(days=days, seed=6), "TLT": _minutes(days=days, seed=7)}


def test_sector_etf_and_cross_asset_moves_come_from_those_rows():
    tab = scalp.build_scalp_table(_sector_set())
    k = ["date", "decision"]
    sub = lambda s: tab[tab["symbol"] == s].set_index(k)
    aapl, xlk, spy, tlt = sub("AAPL"), sub("XLK"), sub("SPY"), sub("TLT")
    j = aapl.join(xlk[["sc_ret_open", "sc_ret_30"]], rsuffix="_x").dropna(subset=["sc_ret_30_x"])
    assert len(j) > 20
    assert np.allclose(j["sc_sec_ret_open"], j["sc_ret_open_x"])
    assert np.allclose(j["sc_sec_ret_30"], j["sc_ret_30_x"])
    assert np.allclose(j["sc_rs_sec"], j["sc_ret_open"] - j["sc_ret_open_x"])
    assert spy["sc_sec_ret_open"].isna().all()  # SPY has no sector
    js = spy.join(tlt[["sc_ret_15"]], rsuffix="_t").dropna(subset=["sc_ret_15_t"])
    assert len(js) > 20 and np.allclose(js["sc_tlt_ret_15"], js["sc_ret_15_t"])
    assert tab["sc_gld_ret_15"].isna().all() and tab["sc_uso_ret_30"].isna().all()  # not in the set
    assert len(tab) == sum(len(scalp.symbol_rows(s, m)) for s, m in _sector_set().items())  # no dup rows


def test_first_hour_return_and_lunch_range_from_the_bars():
    m = _minutes(days=12, seed=5)
    tab = scalp.symbol_rows("AAPL", m)
    reg = scalp.regular(m)
    last = tab["date"].max()
    day = reg[reg["date"] == last].set_index("k")
    row = lambda d: tab[(tab["date"] == last) & (tab["decision"] == d)].iloc[0]
    assert np.isnan(row("t1000")["sc_fh_ret"]) and np.isnan(row("t1100")["sc_lunch_range_atr"])
    assert np.isclose(row("t1030")["sc_fh_ret"], row("t1030")["sc_ret_open"])
    assert np.isclose(row("t1500")["sc_fh_ret"], day.loc[59, "c"] / day.loc[0, "o"] - 1)
    r = row("t1400")
    lh, ll = day.loc[120:239, "h"].max(), day.loc[120:239, "l"].min()
    assert np.isclose(r["sc_lunch_range_atr"], (lh - ll) / day.loc[0, "o"] / r["sc_atr_pct"])
    assert np.isclose(r["sc_lunch_hi_atr"], (day.loc[269, "c"] / lh - 1) / r["sc_atr_pct"])


def test_afternoon_cross_signals_use_only_the_past():
    mins = _sector_set()
    tab = scalp.build_scalp_table(mins)
    last = tab["date"].max()
    pick = lambda t: t.loc[(t["symbol"] == "AAPL") & (t["date"] == last) & (t["decision"] == "t1400")].iloc[0]
    changed = {}
    for s, m in mins.items():  # every name's bars from 14:00 on the last day go wild
        m2 = m.copy()
        tt = pd.to_datetime(m2["t"])
        later = (tt.dt.normalize().dt.tz_localize(None) == last) & (tt.dt.hour * 60 + tt.dt.minute >= 840)
        m2.loc[later, ["o", "h", "l", "c"]] *= 1.3
        changed[s] = m2
    before, after = pick(tab), pick(scalp.build_scalp_table(changed))
    new = ["sc_fh_ret", "sc_lunch_range_atr", "sc_lunch_hi_atr", "sc_lunch_lo_atr", "sc_sec_ret_open",
           "sc_sec_ret_30", "sc_rs_sec", "sc_rs_sec_30", "sc_tlt_ret_15", "sc_tlt_ret_30"]
    assert all(before[c] == before[c] for c in new)  # all defined at 14:00
    bad = [c for c in new if not np.isclose(before[c], after[c])]
    assert not bad, bad


def test_micro_cost_follows_its_fee_math_and_exceeds_full_size():
    """MICRO_COST_BPS = one tick / price + round-trip fees / micro notional, rounded up to 0.1 bp.
    A micro has 1/10 the notional of the full-size contract at a similar fee, so it costs more."""
    import math
    from research_desk import config
    for sym, (tick_pts, price, mult, fees) in config.MICRO_SPECS.items():
        bps = (tick_pts / price + fees / (mult * price)) * 1e4
        assert config.MICRO_COST_BPS[sym] == math.ceil(bps * 10) / 10, sym
        assert config.MICRO_COST_BPS[sym] > config.FUTURES_COST_BPS[sym], sym
    assert set(config.MICRO_COST_BPS) == {"SPY", "QQQ", "IWM", "DIA"}


def test_event_futures_costs_follow_their_fee_math_and_micros_cost_more():
    """FUTURES_EVENT_COST_BPS = one tick / price + round-trip fees / notional, rounded up to 0.1 bp."""
    import math
    from research_desk import config
    for sym, (tick_pts, price, mult, fees) in config.FUTURES_EVENT_SPECS.items():
        bps = (tick_pts / price + fees / (mult * price)) * 1e4
        assert config.FUTURES_EVENT_COST_BPS[sym] == math.ceil(bps * 10 - 1e-9) / 10, sym
    c = config.FUTURES_EVENT_COST_BPS
    assert c["MCL"] > c["CL"] and c["MGC"] > c["GC"] and c["M6E"] > c["6E"]
