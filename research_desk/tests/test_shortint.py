import pandas as pd

from research_desk import build as B


def test_short_interest_attaches_only_published_rows(tmp_path, monkeypatch):
    p = tmp_path / "ev_shortint.csv.gz"
    pd.DataFrame({"symbol": ["AAA", "AAA"],
                  "accepted_utc": ["2024-06-04T04:00:00Z", "2024-06-10T04:00:00Z"],  # 00:00 ET
                  "family": "shortint", "ev_settlement": ["2024-05-15", "2024-05-31"],
                  "ev_dtc": [2.0, 9.0], "ev_short_qty": [1, 2], "ev_si_chg_pct": [5.0, 50.0]}
                 ).to_csv(p, index=False, compression="gzip")
    monkeypatch.setattr(B.config, "SHORTINT_FILE", p)
    df = pd.DataFrame({"symbol": ["AAA", "AAA", "AAA", "BBB"],
                       "date": pd.to_datetime(["2024-06-03", "2024-06-07", "2024-06-10", "2024-06-10"])})
    out = B.apply_shortint(df)
    assert pd.isna(out["pre_dtc"].iloc[0])           # nothing published yet
    assert out["pre_dtc"].iloc[1] == 2.0             # first row, published 06-04
    assert out["pre_dtc"].iloc[2] == 9.0             # published 00:00 ET 06-10, before the open
    assert pd.isna(out["pre_dtc"].iloc[3])
    assert list(out["symbol"]) == ["AAA", "AAA", "AAA", "BBB"]   # row order kept
