"""End-to-end: build -> seed -> evaluate -> watchlist on a fake data client (no network)."""
from __future__ import annotations

from datetime import date, datetime

import numpy as np
import pandas as pd

from research_desk import build, cli, config, tree as T
from research_desk.alpaca import NY

SYMS = ["AAA", "BBB"]


class FakeClient:
    def __init__(self):
        self.requests, self.feed = 0, "sip"
        days = pd.bdate_range("2023-01-03", "2024-04-30")
        rng = np.random.default_rng(1)
        rows = []
        for s in SYMS:
            c = 100 * np.cumprod(1 + rng.normal(0.0005, 0.01, len(days)))
            o = c * (1 + rng.choice([0, 0, 0, 0.03, -0.03], len(days)))  # some 3% gaps
            for d, oo, cc in zip(days, o, c):
                rows.append({"symbol": s, "t": pd.Timestamp(d, tz=NY), "o": oo, "h": max(oo, cc) * 1.01,
                             "l": min(oo, cc) * 0.99, "c": cc, "v": 1e6, "vw": (oo + cc) / 2, "n": 100})
        self.daily = pd.DataFrame(rows)

    def bars(self, symbols, timeframe, start, end):
        self.requests += 1
        start, end = pd.Timestamp(start, tz=NY), pd.Timestamp(end, tz=NY)
        if timeframe == "1Day":
            d = self.daily[self.daily["symbol"].isin(symbols)]
            return d[(d["t"] >= start) & (d["t"] <= end)].reset_index(drop=True)
        if timeframe == "1Hour":
            out = []
            for s in symbols:
                for _, r in self.daily[(self.daily["symbol"] == s) & (self.daily["t"] >= start)].iterrows():
                    for h in range(4, 20):
                        out.append({"symbol": s, "t": r["t"] + pd.Timedelta(hours=h), "o": r["c"], "h": r["c"],
                                    "l": r["c"], "c": r["c"] * (1 + 0.0001 * h), "v": 1e4, "vw": r["c"], "n": 1})
            return pd.DataFrame(out)
        # 1Min: two sessions, linear path from open to close
        out = []
        s = symbols[0]
        d = self.daily[(self.daily["symbol"] == s) & (self.daily["t"] >= start.normalize()) & (self.daily["t"] <= end)]
        for _, r in d.iterrows():
            t = pd.date_range(r["t"] + pd.Timedelta(hours=4), r["t"] + pd.Timedelta(hours=19, minutes=59), freq="1min")
            px = np.linspace(r["o"], r["c"], len(t))
            out.append(pd.DataFrame({"symbol": s, "t": t, "o": px, "h": px * 1.001, "l": px * 0.999, "c": px,
                                     "v": 100.0, "vw": px, "n": 1}))
        return pd.concat(out, ignore_index=True) if out else pd.DataFrame()

    def option_contracts(self, und, exp_gte, exp_lte, k_lo, k_hi, status):
        self.requests += 1
        if status == "active":
            return pd.DataFrame(columns=["symbol", "type", "strike", "expiration"])
        return pd.DataFrame({"symbol": [und + "C", und + "P"], "type": ["call", "put"],
                             "strike": [k_lo, k_hi], "expiration": [str(pd.Timestamp(exp_lte).date())] * 2})

    def option_bars(self, syms, timeframe, start, end):
        self.requests += 1
        return pd.DataFrame({"symbol": syms, "t": [pd.Timestamp(start)] * len(syms),
                             "v": [30.0 if s.endswith("C") else 10.0 for s in syms]})

    def spin_offs(self, symbols, start, end):
        self.requests += 1
        return pd.DataFrame({"symbol": ["AAA"], "date": pd.to_datetime(["2024-03-12"])})

    def news(self, symbols, start, end):
        self.requests += 1
        if pd.Timestamp(start).month == 3 and pd.Timestamp(start).year == 2024:
            return [{"id": 1, "t": "2024-03-11T21:00:00Z", "headline": "AAA Q4 earnings beat", "symbols": ["AAA"], "source": "x"}]
        return []


def test_pipeline(tmp_path, monkeypatch):
    monkeypatch.setenv("RD_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(config, "TREE_FILE", tmp_path / "nodes.json")
    monkeypatch.setattr(config, "DISCOVERY_FEATURES", tmp_path / "disc.csv.gz")
    for k in ("PENNY_DISCOVERY", "PROXY_DISCOVERY", "LEVELS_DISCOVERY", "EVENTS_DISCOVERY", "EARNINGS_FILE",
              "EVERY_DISCOVERY", "SECTOR_FILE", "SHARES_FILE"):  # never the committed files
        monkeypatch.setattr(config, k, tmp_path / f"{k.lower()}.csv")
    monkeypatch.setattr(config, "DAILY_DISCOVERY", tmp_path / "daily.csv.gz")
    monkeypatch.setattr(config, "DAILY_CONTROL", tmp_path / "control.csv.gz")
    monkeypatch.setattr(config, "BIAS_TREE_FILE", tmp_path / "bias_nodes.json")
    monkeypatch.setattr(config, "SCALP_DISCOVERY", tmp_path / "scalp.csv.gz")
    monkeypatch.setattr(config, "SCALP_TREE_FILE", tmp_path / "scalp_nodes.json")
    monkeypatch.setattr(config, "SCALP_SYMBOLS", ("SPY",) + tuple(SYMS[:2]))
    monkeypatch.setattr(config, "REPORTS_DIR", tmp_path / "reports")
    monkeypatch.setattr(build, "Client", FakeClient)
    monkeypatch.setattr(build, "universe", lambda c, home, today: (SYMS, {"source": "test"}))
    monkeypatch.setattr(build, "sp500", lambda: SYMS)

    s = build.run(max_events=10_000, today=date(2024, 4, 30))
    assert "error" not in s.get("control_table", {}), s.get("control_table")
    assert s["events"] > 0 and s["features"]["built"] > 0, s
    assert s["minute"]["failed"] == 0
    df = build.load_table(full=False)
    assert len(df) == s["discovery_rows_committed"] and {"pre_h1_ema_spread", "or15_ret", "out_close_d2"} <= set(df.columns)
    assert (df.loc[(df["symbol"] == "AAA") & (df["date"] == "2024-03-12"), "news_cat"] == "earnings").all()

    assert cli.main(["seed"]) == 0
    assert cli.main(["evaluate", "--window", "discovery"]) == 0
    tree = T.load()
    assert all(n["status"] != "proposed" for n in tree["nodes"]), [n["status"] for n in tree["nodes"]]
    assert cli.main(["report"]) == 0 and (tmp_path / "reports" / "tree.md").exists()
    assert cli.main(["watchlist"]) == 0
    wl = list((tmp_path / "reports" / "watchlist").glob("*.md"))
    assert [p.name for p in wl] == ["2024-04-30.md"]  # last session, even with no event on it
    assert "No rule has passed validation yet" in wl[0].read_text()

    # Stage 1: the daily bias table covers every event, minute file or not.
    assert s["daily_table"]["rows"] == s["events"], s["daily_table"]
    bt = build.load_table(full=False, stage="bias")
    assert {"out_dopen_eod", "out_dclose_d20", "d0_close_pos"} <= set(bt.columns)
    assert cli.main(["seed", "--stage", "bias"]) == 0
    assert cli.main(["evaluate", "--window", "discovery", "--stage", "bias"]) == 0
    assert all(n["status"] != "proposed" for n in T.load(tmp_path / "bias_nodes.json")["nodes"])

    # Scalp stage (scalp.py): every session of the scalp symbols, its own tree.
    assert s["scalp_table"].get("rows", 0) > 0, s.get("scalp_table")
    st = build.load_table(full=False, stage="scalp")
    assert {"sc_vwap_dist_atr", "out_t1000_m15", "out_t1530_eod"} <= set(st.columns)
    assert cli.main(["seed", "--stage", "scalp"]) == 0
    assert cli.main(["evaluate", "--window", "discovery", "--stage", "scalp"]) == 0
    assert all(n["status"] != "proposed" for n in T.load(tmp_path / "scalp_nodes.json")["nodes"])


def test_pipeline_leaves_repo_outputs_alone(tmp_path, monkeypatch):
    """The pipeline test must write only under tmp_path (Atlas rule 4)."""
    import research_desk
    root = __import__("pathlib").Path(research_desk.__file__).parent
    watched = [root / "tree" / "nodes.json", root / "data" / "features_discovery.csv.gz",
               root / "tree" / "bias_nodes.json", root / "data" / "daily_discovery.csv.gz",
               root / "data" / "daily_control_discovery.csv.gz",
               root / "data" / "scalp_discovery.csv.gz", root / "tree" / "scalp_nodes.json"]
    before = {p: (p.stat().st_mtime_ns if p.exists() else None) for p in watched}
    test_pipeline(tmp_path, monkeypatch)
    after = {p: (p.stat().st_mtime_ns if p.exists() else None) for p in watched}
    assert before == after
