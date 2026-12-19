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
