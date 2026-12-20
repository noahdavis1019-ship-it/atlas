"""Every-day stage (everyday.py) and SEC metadata (secmeta.py): sector from SIC, point-in-time
shares outstanding, sector-relative returns. No network."""
from __future__ import annotations

import gzip
import json

import numpy as np
import pandas as pd

from research_desk import earnings, everyday, secmeta


def _daily(syms=("AAA", "BBB", "XLK", "XLF", "SPY"), days=80, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for j, s in enumerate(syms):
        px = 50.0 + 10 * j
        for d in pd.bdate_range("2024-01-02", periods=days):
            o = px * (1 + rng.normal(0, 0.004))
            c = o * (1 + rng.normal(0, 0.01))
            rows.append({"symbol": s, "date": d, "o": o, "h": max(o, c) * 1.003, "l": min(o, c) * 0.997,
                         "c": c, "v": 1e6 * (1 + j)})
            px = c
    return pd.DataFrame(rows)


SECT = pd.DataFrame({"symbol": ["AAA", "BBB"], "sic": [7372, 6022], "sector": ["XLK", "XLF"]})


def _spy(d):
    return d[d["symbol"] == "SPY"].set_index("date")["c"]


def test_sic_map_known_industries():
    cases = {7372: "XLK", 3674: "XLK", 6022: "XLF", 2834: "XLV", 3841: "XLV", 1311: "XLE",
             2911: "XLE", 4911: "XLU", 6798: "XLRE", 4813: "XLC", 5812: "XLY", 3711: "XLY",
             2080: "XLP", 5411: "XLP", 2821: "XLB", 3721: "XLI", 4512: "XLI", 1531: "XLY"}
    for sic, want in cases.items():
        assert secmeta.sic_to_sector(sic) == want, (sic, secmeta.sic_to_sector(sic), want)
    assert secmeta.sic_to_sector(6770) is None      # blank check: no operating sector
    assert secmeta.sic_to_sector(None) is None and secmeta.sic_to_sector("") is None
    assert set(v for _, _, v in secmeta._SIC_RANGES if v) <= set(secmeta.SECTORS)


def test_shares_are_point_in_time_and_classes_summed():
    concept = {"units": {"shares": [
        {"end": "2024-03-31", "val": 100, "accn": "A1", "filed": "2024-04-25"},
        {"end": "2024-03-31", "val": 50, "accn": "A1", "filed": "2024-04-25", "frame": "classB"},
        {"end": "2024-06-30", "val": 120, "accn": "A2", "filed": "2024-07-25"},
    ]}}
    sh = secmeta.parse_shares(concept)
    assert list(sh["shares"]) == [150, 120]  # two classes in one filing are summed
    ser = sh.assign(symbol="AAA")
    got = secmeta.shares_asof(ser, pd.Series(["AAA"] * 4 + ["ZZZ"]),
                              pd.to_datetime(["2024-04-24", "2024-04-25", "2024-04-26", "2024-07-26",
                                              "2024-05-01"]))
    assert np.isnan(got[0]) and np.isnan(got[1])  # not before filing, not on the filing day
    assert got[2] == 150 and got[3] == 120
    assert np.isnan(got[4])  # unknown issuer: NaN, not zero


def test_every_table_rows_sector_relative_and_mcap():
    d = _daily()
    sh = pd.DataFrame({"symbol": ["AAA"], "filed": pd.to_datetime(["2024-01-01"]), "shares": [1e7]})
    ev = everyday.sessions(d, ["AAA", "BBB"])
    fac = np.where(ev["symbol"].eq("AAA"), 2.0, 1.0)  # AAA: a later 2-for-1 split halved old closes
    tab = everyday.build_every_table(d, ["AAA", "BBB", "XLK"], _spy(d), None, SECT, sh, raw_factor=fac)
    assert set(tab["symbol"]) == {"AAA", "BBB"}  # sector ETFs are references, not rows
    assert (tab.groupby("symbol").size() == 79).all()  # every session after the first
    assert not [c for c in tab.columns if c.endswith("_eod") or c.endswith("_d20")]
    r = tab[tab["symbol"] == "AAA"].iloc[30]
    a = d[d["symbol"] == "AAA"].reset_index(drop=True)
    k = d[d["symbol"] == "XLK"].reset_index(drop=True)
    i = a.index[a["date"] == r["date"]][0]
    assert np.isclose(r["d0_ret"], a.loc[i, "c"] / a.loc[i - 1, "c"] - 1)
    assert np.isclose(r["d0_sector_ret5"], k.loc[i, "c"] / k.loc[i - 5, "c"] - 1)
    assert np.isclose(r["pre_sector_ret5"], k.loc[i - 1, "c"] / k.loc[i - 6, "c"] - 1)
    assert np.isclose(r["pre_rel_sector5"], (a.loc[i - 1, "c"] / a.loc[i - 6, "c"] - 1) - r["pre_sector_ret5"])
    assert np.isclose(r["d0_rel_sector5"], r["d0_ret5"] - r["d0_sector_ret5"])
    assert r["sector"] == "XLK"
    assert np.isclose(r["pre_mcap"], a.loc[i - 1, "c"] * 2.0 * 1e7)  # raw prior close x shares
    assert tab.loc[tab["symbol"] == "BBB", "pre_mcap"].isna().all()  # no shares filed: unknown


def test_pre_columns_do_not_see_the_session():
    d = _daily()
    sh = pd.DataFrame({"symbol": ["AAA", "BBB"], "filed": pd.to_datetime(["2024-01-01"] * 2), "shares": [1e7, 2e7]})
    tab = everyday.build_every_table(d, ["AAA", "BBB"], _spy(d), None, SECT, sh)
    day = tab["date"].sort_values().unique()[60]
    d2 = d.copy()
    later = d2["date"] >= day
    d2.loc[later, ["h", "c", "v"]] *= 1.3  # the session's own close/volume and all later ones change
    tab2 = everyday.build_every_table(d2, ["AAA", "BBB"], _spy(d2), None, SECT, sh)
    a = tab[tab["date"] == day].set_index("symbol")
    b = tab2[tab2["date"] == day].set_index("symbol")
    pre = [c for c in tab.columns if c.startswith("pre_")]
    assert {"pre_rel_sector5", "pre_sector_ret5", "pre_ret1", "pre_mcap", "pre_turnover20"} <= set(pre)
    assert np.allclose(a[pre].astype(float), b.loc[a.index, pre].astype(float), equal_nan=True)


def test_submissions_cache_without_sic_is_refetched(tmp_path):
    """Files cached before 2026-12-18 have no "sic" key: update() must fetch them again."""
    p = tmp_path / earnings.EDGAR_DIR
    p.mkdir()
    old = p / "AAA.json.gz"
    with gzip.open(old, "wt") as f:
        json.dump({"filings": {"recent": {"form": [], "acceptanceDateTime": [], "items": []}}}, f)
    new = p / "BBB.json.gz"
    with gzip.open(new, "wt") as f:
        json.dump({"sic": "7372", "filings": {"recent": {"form": [], "acceptanceDateTime": [], "items": []}}}, f)
    assert not earnings._has_sic(old) and earnings._has_sic(new)
    with gzip.open(new, "rt") as f:
        assert secmeta.parse_sic(json.load(f)) == 7372
    got = secmeta.load_sic(tmp_path, ["AAA", "BBB", "CCC"])
    assert list(got["symbol"]) == ["BBB"] and got["sector"].iloc[0] == "XLK"


def test_seeds():
    ids = {s["id"] for s in everyday.seeds()}
    assert {"E-dopen-d1", "E-dclose-d10"} <= ids
    assert not any(s["hold"] in ("eod", "d20") for s in everyday.seeds())


def test_sector_is_known_at_the_open_but_day0_columns_are_not():
    from research_desk import tree as T
    cols = ["sector", "sic", "d0_rel_sector", "pre_ret5", "gap_dir"]
    node = {"id": "x", "side": "against_gap", "decision": "dopen", "hold": "d5", "filter": "sector == 'XLV'"}
    T.validate_spec(node, cols)  # a static industry label is known before the open
    bad = dict(node, filter="d0_rel_sector < 0")
    try:
        T.validate_spec(bad, cols)
        raise AssertionError("d0_ column accepted at the open")
    except T.TreeError:
        pass


def test_pre_tight_needs_both_price_and_dollar_volume_from_before_the_open():
    # pre_tight: the tight-weekly-options proxy universe (head of desk, 2026-12-19). One reason to
    # fail: the flag does not equal (prior close >= $20) & (prior close x 20-day avg volume >= $50M).
    t = pd.DataFrame({"prev_c": [25.0, 19.99, 25.0, 25.0, np.nan, 20.0],
                      "pre_avgvol20": [3e6, 3e6, 1.9e6, np.nan, 3e6, 2.5e6]})
    got = everyday.add_pre_tight(t)["pre_tight"].tolist()
    assert got == [1, 0, 0, 0, 0, 1]
    assert everyday.add_pre_tight(t.iloc[:0])["pre_tight"].tolist() == []


def test_load_table_every_has_pre_tight(tmp_path, monkeypatch):
    from research_desk import build, config
    d = _daily()
    tab = everyday.build_every_table(d, ["AAA", "BBB"], _spy(d), d[d["symbol"] == "SPY"].set_index("date")["o"], SECT)
    p = tmp_path / "every.csv.gz"
    tab.drop(columns=["pre_tight"], errors="ignore").to_csv(p, index=False)
    monkeypatch.setattr(config, "EVERY_DISCOVERY", p)
    got = build.load_table(False, "every")
    assert "pre_tight" in got.columns and set(got["pre_tight"].unique()) <= {0, 1}


def _struct_tab():
    # two names, 150 sessions; AAA climbs steadily (every close is a 20-session high from row 19),
    # BBB is flat then jumps once. pre_atr_pct rises for AAA so ranks are predictable.
    days = pd.bdate_range("2024-01-02", periods=150)
    a = pd.DataFrame({"symbol": "AAA", "date": days, "d0_ret": 0.01, "pre_atr_pct": np.arange(150) / 1000.0})
    b_ret = np.zeros(150)
    b_ret[100] = 0.05
    b = pd.DataFrame({"symbol": "BBB", "date": days, "d0_ret": b_ret, "pre_atr_pct": 0.02})
    t = pd.concat([b, a], ignore_index=True)  # out of order on purpose
    t.loc[t.groupby("symbol").head(1).index, "d0_ret"] = np.nan  # first row has no prior close
    return t


def test_new_20_session_high_flags_are_per_name_and_pre_is_yesterdays():
    # One reason to fail: d0_hi20 is not "today's close >= the max of the last 20 closes incl. today"
    # computed per name, or pre_hi20 is not yesterday's d0_hi20 of the same name.
    out = everyday.add_price_structure(_struct_tab()).sort_values(["symbol", "date"])
    a, b = out[out.symbol == "AAA"], out[out.symbol == "BBB"]
    assert a["d0_hi20"].iloc[:19].eq(0).all() and a["d0_hi20"].iloc[19:].eq(1).all()
    assert a["pre_hi20"].iloc[:20].eq(0).all() and a["pre_hi20"].iloc[20:].eq(1).all()
    # flat BBB: a tie with the running max is a 20-session high only from row 19; the jump on row 100 is one
    assert b["d0_hi20"].iloc[100] == 1 and b["pre_hi20"].iloc[101] == 1
    assert b["pre_hi20"].iloc[100] == b["d0_hi20"].iloc[99]


def test_atr_rank_uses_only_the_prior_120_values_of_the_same_name():
    # One reason to fail: pre_atr_q120 is not the share of the name's PRIOR 120 pre_atr_pct values <= today's.
    t = _struct_tab()
    out = everyday.add_price_structure(t).sort_values(["symbol", "date"])
    a = out[out.symbol == "AAA"]["pre_atr_q120"].to_numpy()
    assert np.isnan(a[:120]).all()
    assert (a[120:] == 1.0).all()  # rising series: every prior value is lower
    t2 = t.copy()
    t2.loc[(t2.symbol == "AAA") & (t2.date == t2.date.max()), "pre_atr_pct"] = -1.0  # change only the last row
    a2 = everyday.add_price_structure(t2).sort_values(["symbol", "date"])
    a2 = a2[a2.symbol == "AAA"]["pre_atr_q120"].to_numpy()
    assert (a2[120:-1] == 1.0).all() and a2[-1] == 0.0  # earlier rows unchanged: no look-ahead


def test_spy_day_return_comes_from_consecutive_proxy_closes():
    # One reason to fail: d0_spy_ret(t) != SPY close(t) / close(t-1) - 1, with close(t) = next row's prev_c.
    px = pd.DataFrame({"symbol": ["SPY"] * 4 + ["QQQ"] * 4,
                       "date": list(pd.bdate_range("2024-01-02", periods=4)) * 2,
                       "prev_c": [100.0, 101.0, 99.0, 99.99, 1, 2, 3, 4]})
    s = everyday.spy_day_returns(px)
    assert np.isclose(s.iloc[0], 0.01) and np.isclose(s.iloc[1], 99 / 101 - 1) and np.isclose(s.iloc[2], 99.99 / 99 - 1)
    assert np.isnan(s.iloc[3])  # no next row: unknown, not zero


def _earn_setup():
    sess = pd.bdate_range("2024-01-02", "2025-06-30")
    sess = sess[sess != pd.Timestamp("2024-07-04")]  # a holiday: not a session
    dates = [pd.Timestamp("2024-01-25") + pd.Timedelta(days=91 * i) for i in range(6)]
    dates = [sess[sess.searchsorted(d)] for d in dates]  # report on a session
    earn = pd.DataFrame({"symbol": "AAA", "date": dates})
    return sess, earn, dates


def _k(tab, sess, earn, sym, day):
    out = everyday.add_expected_earnings(tab, earn, sess)
    return out[(out.symbol == sym) & (out.date == day)].iloc[0]


def test_expected_earnings_counts_sessions_to_last_plus_median_gap():
    # One reason to fail: pre_earn_k at date t is not the number of sessions in (t, E], where E is the
    # first session on/after (last prior report + median gap between prior reports).
    sess, earn, dates = _earn_setup()
    tab = pd.DataFrame({"symbol": "AAA", "date": sess})
    gaps = np.diff(np.array(dates[:3], dtype="datetime64[D]")).astype(int)
    e_sess = sess[sess.searchsorted(dates[2] + pd.Timedelta(days=int(np.median(gaps))))]
    t = sess[sess.searchsorted(e_sess) - 6]
    row = _k(tab, sess, earn.iloc[:3], "AAA", t)  # only three reports exist, all before t
    assert row["pre_earn_n"] == 3 and row["pre_earn_k"] == 6


def test_expected_earnings_needs_three_prior_reports_and_ignores_today_and_future():
    # One reason to fail: a report dated today or later changes today's value (look-ahead), or fewer
    # than 3 prior reports still give a value.
    sess, earn, dates = _earn_setup()
    tab = pd.DataFrame({"symbol": ["AAA"] * len(sess) + ["BBB"] * len(sess), "date": list(sess) * 2})
    t = sess[sess.searchsorted(dates[3]) - 10]  # before the 4th report: 3 prior
    base = _k(tab, sess, earn.iloc[:3], "AAA", t)
    assert base["pre_earn_n"] == 3 and base["pre_earn_k"] > 0
    extra = pd.DataFrame({"symbol": ["AAA", "AAA"], "date": [t, t + pd.Timedelta(days=3)]})  # today + future
    got = _k(tab, sess, pd.concat([earn, extra]), "AAA", t)
    assert got["pre_earn_k"] == base["pre_earn_k"] and got["pre_earn_n"] == 3
    assert np.isnan(_k(tab, sess, earn, "AAA", dates[2])["pre_earn_k"])  # only 2 prior at dates[2]
    assert np.isnan(_k(tab, sess, earn, "BBB", t)["pre_earn_k"])  # another name's reports don't leak


def test_expected_earnings_keeps_the_later_of_a_close_pair_using_only_past_dates():
    # One reason to fail: a pre-announcement < 50 days before the real report shortens the median gap.
    sess, earn, dates = _earn_setup()
    pre = pd.DataFrame({"symbol": ["AAA"], "date": [sess[sess.searchsorted(dates[2] - pd.Timedelta(days=20))]]})
    t = dates[4] - pd.Timedelta(days=30)
    t = sess[sess.searchsorted(t)]
    tab = pd.DataFrame({"symbol": "AAA", "date": sess})
    clean = _k(tab, sess, earn, "AAA", t)
    noisy = _k(tab, sess, pd.concat([earn, pre]), "AAA", t)
    assert noisy["pre_earn_k"] == clean["pre_earn_k"] and noisy["pre_earn_n"] == clean["pre_earn_n"]


def test_expected_earnings_skips_non_sessions():
    # One reason to fail: the count includes a holiday (2024-07-04 is not in the session calendar).
    sess = pd.bdate_range("2024-01-02", "2024-12-31")
    sess = sess[sess != pd.Timestamp("2024-07-04")]
    earn = pd.DataFrame({"symbol": "AAA", "date": pd.to_datetime(["2024-01-05", "2024-03-08", "2024-05-10"])})
    tab = pd.DataFrame({"symbol": "AAA", "date": sess})
    # median gap 63 days -> E = 2024-07-12 (a Friday session); from 2024-07-01: 07-02,03,05,08,09,10,11,12 = 8
    assert _k(tab, sess, earn, "AAA", pd.Timestamp("2024-07-01"))["pre_earn_k"] == 8


def test_load_table_every_takes_report_dates_from_its_own_earn_8k(tmp_path, monkeypatch):
    # One reason to fail: load_table reads report dates from somewhere other than the table's own
    # earn_8k (catalysts/earnings_8k.csv holds only gap-event days and has no 'ZZQ').
    from research_desk import build, config
    sess = pd.bdate_range("2024-01-02", "2024-12-31")
    rep = pd.to_datetime(["2024-01-25", "2024-04-25", "2024-07-25"])
    tab = pd.DataFrame({"symbol": "ZZQ", "date": sess, "prev_date": sess - pd.Timedelta(days=1),
                        "prev_c": 30.0, "pre_avgvol20": 5e6, "d0_ret": 0.0, "pre_atr_pct": 0.02,
                        "earn_8k": [1 if d in set(rep) else 0 for d in sess]})
    p = tmp_path / "every.csv.gz"
    tab.to_csv(p, index=False)
    monkeypatch.setattr(config, "EVERY_DISCOVERY", p)
    monkeypatch.setattr(config, "PROXY_DISCOVERY", tmp_path / "none.csv.gz")
    got = build.load_table(False, "every").set_index("date")
    assert got.loc["2024-08-01", "pre_earn_n"] == 3
    assert got.loc["2024-08-01", "pre_earn_k"] > 0  # E = 2024-07-25 + 91 days = 2024-10-24


def test_known_next_report_counts_sessions_to_the_actual_next_report_strictly_after_today():
    # One reason to fail: pre_earn_conf_k at t is not the number of sessions in (t, next report > t]
    # for the same name (a report dated t itself, or another name's report, must not count).
    sess = pd.bdate_range("2024-01-02", "2024-03-29")
    sess = sess[sess != pd.Timestamp("2024-02-19")]  # holiday
    earn = pd.DataFrame({"symbol": ["AAA", "AAA", "BBB"],
                         "date": pd.to_datetime(["2024-01-10", "2024-02-21", "2024-01-05"])})
    tab = pd.DataFrame({"symbol": ["AAA"] * len(sess) + ["BBB"] * len(sess), "date": list(sess) * 2})
    out = everyday.add_known_earnings(tab, earn, sess).set_index(["symbol", "date"])["pre_earn_conf_k"]
    assert out[("AAA", pd.Timestamp("2024-01-03"))] == 5          # 01-04,05,08,09,10
    assert out[("AAA", pd.Timestamp("2024-01-10"))] == 29          # today's report excluded: next is 02-21
    assert out[("AAA", pd.Timestamp("2024-02-13"))] == 5           # 14,15,16,20,21 (19th is a holiday)
    assert np.isnan(out[("AAA", pd.Timestamp("2024-02-21"))])      # no later report: unknown
    assert np.isnan(out[("BBB", pd.Timestamp("2024-01-08"))])      # BBB has none after 01-05


def _pred_setup():
    sess = pd.bdate_range("2023-01-02", "2024-12-31")
    sess = sess[sess != pd.Timestamp("2024-07-04")]  # holiday
    rep = pd.DataFrame({"symbol": ["AAA", "AAA", "BBB"],
                        "date": pd.to_datetime(["2023-02-07", "2023-07-06", "2023-03-01"]),
                        "when": ["B", "A", "B"], "scheduled": [1, 1, 0]})
    tab = pd.DataFrame({"symbol": ["AAA"] * len(sess) + ["BBB"] * len(sess), "date": list(sess) * 2})
    return sess, rep, tab


def _pk(out, sym, day):
    return out[(out.symbol == sym) & (out.date == pd.Timestamp(day))]["pre_earn_pred_k"].iloc[0]


def test_predicted_report_is_last_years_scheduled_report_plus_364_days_as_first_public_session():
    # One reason to fail: pre_earn_pred_k at t is not the sessions in (t, P], P = first public session of
    # (a past scheduled report + 364 days): same day for B, the next session for A, the next session if a holiday.
    sess, rep, tab = _pred_setup()
    out = everyday.add_predicted_earnings(tab, rep, sess)
    # 2023-02-07 (B) + 364 = 2024-02-06 -> P = 2024-02-06; 6 sessions before is 2024-01-29
    assert _pk(out, "AAA", "2024-01-29") == 6
    # 2023-07-06 (A) + 364 = 2024-07-04 (holiday) -> 2024-07-05, then A -> next session 2024-07-08
    assert _pk(out, "AAA", "2024-06-27") == 6   # 06-28, 07-01, 02, 03, 05, 08 (07-04 not a session)
    assert np.isnan(_pk(out, "BBB", "2024-02-20"))   # BBB's only report is unscheduled: not projected


def test_predicted_report_ignores_the_future_and_actual_reports():
    # One reason to fail: a report dated on/after t changes the prediction (look-ahead), or the prediction
    # depends on whether an actual report follows.
    sess, rep, tab = _pred_setup()
    base = everyday.add_predicted_earnings(tab, rep, sess)
    more = pd.concat([rep, pd.DataFrame({"symbol": ["AAA"], "date": [pd.Timestamp("2024-01-30")],
                                         "when": ["B"], "scheduled": [1]})])
    after = everyday.add_predicted_earnings(tab, more, sess)
    assert _pk(after, "AAA", "2024-01-29") == _pk(base, "AAA", "2024-01-29") == 6
    assert np.isnan(_pk(base, "AAA", "2023-01-03"))   # no report a year before -> no prediction
