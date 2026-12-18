import numpy as np
import pandas as pd

from research_desk import catalyst_stage as C


def _daily():
    dates = pd.bdate_range("2024-01-01", periods=300)
    rows = []
    for s, base in (("AAA", 50.0), ("SPY", 400.0)):
        p = base * np.cumprod(1 + 0.001 * np.sin(np.arange(len(dates))))
        for i, d in enumerate(dates):
            rows.append({"symbol": s, "date": d, "o": p[i] * 0.999, "h": p[i] * 1.01,
                         "l": p[i] * 0.99, "c": p[i], "v": 1e6})
    return pd.DataFrame(rows)


def _flags():
    return pd.DataFrame({
        "symbol": ["AAA", "AAA", "AAA"],
        # 08:00 ET same-day entry; 12:00 ET next-day entry; Saturday -> Monday
        "accepted_utc": ["2024-06-04T12:00:00Z", "2024-06-04T16:00:00Z", "2024-06-08T15:00:00Z"],
        "family": ["form4_buys", "form4_buys", "nt_filings"],
        "ev_value_usd": [1e5, 2e5, np.nan],
    })


def test_entry_session_follows_acceptance_time():
    t = C.build_events_table(_flags(), _daily(), None)
    got = dict(zip(t["ev_value_usd"].fillna(-1), pd.to_datetime(t["date"]).dt.strftime("%Y-%m-%d")))
    assert got[1e5] == "2024-06-04"      # before 09:30 ET: that day's open
    assert got[2e5] == "2024-06-05"      # during the session: next open
    assert got[-1] == "2024-06-10"       # weekend: Monday


def test_outcomes_from_entry_open_and_no_future_in_features():
    d = _daily()
    t = C.build_events_table(_flags(), d, None)
    r = t[t["ev_value_usd"] == 1e5].iloc[0]
    a = d[d["symbol"] == "AAA"].reset_index(drop=True)
    i = a.index[a["date"] == pd.Timestamp("2024-06-04")][0]
    assert abs(r["out_evopen_d5"] - (a["c"][i + 5] / a["o"][i] - 1)) < 1e-12
    assert abs(r["out_evopen_eod"] - (a["c"][i] / a["o"][i] - 1)) < 1e-12
    d2 = d.copy()
    d2.loc[d2["date"] >= pd.Timestamp("2024-06-04"), "c"] *= 1.5
    t2 = C.build_events_table(_flags(), d2, None)
    pre = [c for c in t.columns if c.startswith("pre_")]
    assert pre and np.allclose(t[pre].iloc[0].astype(float), t2[pre].iloc[0].astype(float), equal_nan=True)


def test_seeds_cover_both_sides_for_each_family():
    ids = {s["id"] for s in C.seeds(["form4_buys"])}
    assert {"E-form4_buys-d5-L", "E-form4_buys-d5-S"} <= ids


def test_loads_event_desk_tables(tmp_path):
    (tmp_path / "form4_buys.csv").write_text("symbol,filed,n_buyers,cluster\nAAA,2024-06-04,2,1\n")
    (tmp_path / "items_8k.csv").write_text(
        "symbol,accepted_utc,filed,item_502,item_101,item_801\nAAA,2024-06-04T12:00:00Z,2024-06-04,1,0,1\n")
    f = C.load_flags(tmp_path)
    fams = sorted(f["family"])
    assert fams == ["8k_502", "8k_801", "form4_buys"]
    t = C.build_events_table(f, _daily(), None)
    got = dict(zip(t["family"], pd.to_datetime(t["date"]).dt.strftime("%Y-%m-%d")))
    assert got["form4_buys"] == "2024-06-05"   # filed date only: next session's open
    assert got["8k_502"] == "2024-06-04"       # accepted 08:00 ET: same day
    assert "ev_cluster" in t.columns and t.loc[t["family"] == "form4_buys", "ev_cluster"].iloc[0] == 1
