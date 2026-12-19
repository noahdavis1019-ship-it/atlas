"""RSI(2) futures paper forward test: the rule, the time window, idempotency, the record and the report."""
import numpy as np
import pandas as pd
import pytest

from research_desk import forward as F

NY = "America/New_York"


class FakeClient:
    """No network: a session calendar, daily SIP closes and IEX minute closes from arrays."""

    def __init__(self, closes, minute_px, half_day=False, closed=False, fail=()):
        self.closes, self.minute_px, self.half_day, self.closed, self.fail = closes, minute_px, half_day, closed, fail

    def session(self, day):
        if self.closed:
            return None
        d = pd.Timestamp(day).strftime("%Y-%m-%d")
        close = "13:00" if self.half_day else "16:00"
        return {"open": pd.Timestamp(f"{d} 09:30").tz_localize(NY), "close": pd.Timestamp(f"{d} {close}").tz_localize(NY)}

    def bars(self, symbols, timeframe, start, end):
        rows = []
        for s in symbols:
            if s in self.fail:
                continue
            days = pd.bdate_range(end=pd.Timestamp(end).tz_convert(NY).normalize() - pd.Timedelta(days=1),
                                  periods=len(self.closes[s]), tz=NY)
            rows += [{"symbol": s, "t": t, "c": c} for t, c in zip(days, self.closes[s])]
        return pd.DataFrame(rows, columns=["symbol", "t", "c"])

    def recent_bars(self, symbols, timeframe, start, end):
        rows = [{"symbol": s, "t": pd.Timestamp(end).tz_convert(NY).floor("min"), "c": self.minute_px[s]}
                for s in symbols if s not in self.fail]
        return pd.DataFrame(rows, columns=["symbol", "t", "c"])


def uptrend_then_dip():
    # 250 rising closes then two down days: above the 200-day, RSI(2) near 0
    c = list(np.linspace(100, 150, 250)) + [147, 144]
    return np.array(c)


def flat():
    return np.full(252, 100.0) + np.tile([0.5, -0.5], 126)


def client(dip_etfs=("SPY",), price=143.0, **kw):
    closes = {e: (uptrend_then_dip() if e in dip_etfs else flat()) for e in F.ETFS}
    px = {e: (price if e in dip_etfs else 100.2) for e in F.ETFS}
    return FakeClient(closes, px, **kw)


def at(s):
    return pd.Timestamp(s).tz_localize(NY)


def test_rsi_matches_hand_value():
    # two straight drops after rises: RSI(2) must be low; straight rises: 100
    assert F.rsi(np.arange(1, 70, dtype=float)) == 100.0
    assert F.rsi(uptrend_then_dip()) < 10


def test_decide_enter_hold_exit():
    c = uptrend_then_dip()
    assert F.decide(c, 143.0, None)["action"] == "enter"
    assert F.decide(c, 143.0, 0)["action"] == "hold"          # still below the 5-day average
    assert F.decide(c, 160.0, 0)["action"] == "exit"          # back above the 5-day average
    assert F.decide(c, 143.0, F.MAX_HOLD - 1)["action"] == "exit"  # time stop
    down = np.linspace(150, 100, 252)
    assert F.decide(down, 99.0, None)["action"] == "none"     # dip below the 200-day: no trade


def test_step_records_one_row_per_etf_and_is_idempotent(tmp_path):
    cl = client()
    r1 = F.step(cl, at("2027-01-05 15:46"), tmp_path)
    assert r1["attempted"] == 4 and r1["succeeded"] == 4
    assert [a["etf"] for a in r1["actions"]] == ["SPY"]
    rows = F.read_rows(tmp_path / "decisions.csv")
    assert [r["action"] for r in rows] == ["enter", "none", "none", "none"]
    assert rows[0]["future"] == "MES" and rows[0]["late"] == "0"
    r2 = F.step(cl, at("2027-01-05 16:15"), tmp_path)
    assert r2["skipped"] == {"already decided today": 1}
    assert len(F.read_rows(tmp_path / "decisions.csv")) == 4


def test_window_and_closed_days(tmp_path):
    assert F.step(client(), at("2027-01-05 15:00"), tmp_path)["skipped"] == {"before the decision window": 1}
    assert F.step(client(), at("2027-01-05 15:44"), tmp_path)["skipped"] == {"before the decision window": 1}
    assert F.step(client(), at("2027-01-05 19:30"), tmp_path)["skipped"] == {"after the decision window": 1}
    assert F.step(client(closed=True), at("2027-01-05 15:46"), tmp_path)["skipped"] == {"no session today": 1}
    # half day: 12:45 is the decision time, 15:46 is after the window closes at 16:00
    r = F.step(client(half_day=True), at("2027-01-05 12:46"), tmp_path)
    assert r["succeeded"] == 4


def test_late_run_is_flagged(tmp_path):
    F.step(client(), at("2027-01-05 15:58"), tmp_path)
    assert {r["late"] for r in F.read_rows(tmp_path / "decisions.csv")} == {"1"}


def test_one_failing_etf_does_not_stop_the_others(tmp_path):
    r = F.step(client(fail=("QQQ",)), at("2027-01-05 15:46"), tmp_path)
    assert r["succeeded"] == 3 and "QQQ: too little data" in r["skipped"]


def test_hold_count_carries_across_days_and_exits_on_time_stop(tmp_path):
    cl = client()
    F.step(cl, at("2027-01-04 15:46"), tmp_path)  # enter
    for i, day in enumerate(pd.bdate_range("2027-01-05", periods=F.MAX_HOLD + 1)):
        F.step(cl, at(f"{day:%Y-%m-%d} 15:46"), tmp_path)
    spy = [r for r in F.read_rows(tmp_path / "decisions.csv") if r["etf"] == "SPY"]
    assert [r["action"] for r in spy[:F.MAX_HOLD + 1]] == ["enter"] + ["hold"] * (F.MAX_HOLD - 1) + ["exit"]
    assert spy[F.MAX_HOLD]["held_sessions"] == str(F.MAX_HOLD)
    assert spy[F.MAX_HOLD + 1]["action"] == "enter"  # flat again, dip still there: re-enters next day


def test_report_pairs_trades_and_compares_to_benchmark(tmp_path):
    rows = [
        _row("2027-01-04", "SPY", 100, 50, action="enter"),
        _row("2027-01-05", "SPY", 102, 50, action="exit"),
        dict(_row("2027-01-05", "QQQ", 200, 50, action="enter"), late="1"),
    ]
    t = F.trades(rows)
    assert list(t["move_pct"].round(2)) == [2.0, 0.0] and list(t["open"]) == [False, True]
    daily = pd.DataFrame([{"symbol": e, "t": pd.Timestamp(d).tz_localize(NY), "c": c}
                          for e in F.ETFS for d, c in (("2027-01-01", 100), ("2027-01-05", 110))])
    assert F.benchmark(daily, "2027-01-04") == pytest.approx(0.42 * 10)
    text = F.report(rows, daily)
    assert "+1.50%" in text and "+4.20%" in text and "1 decision rows late" in text


def test_alert_names_the_future_and_the_reason():
    a = {"action": "enter", "etf": "SPY", "future": "MES", "price": "143.0", "rsi2": "3.10",
         "sma200": "125.0", "sma5": "146", "held_sessions": "", "late": 0}
    text = F.alert([a])
    assert "BUY MES" in text and "RSI(2) 3.10" in text


def _row(date, etf, price, rsi2, sma200=50.0, sma5=1e9, action="none"):
    return {"date": date, "etf": etf, "price": str(price), "rsi2": str(rsi2), "sma200": str(sma200),
            "sma5": str(sma5), "action": action, "late": "0"}


def test_broad_variant_enters_only_when_two_dip_and_keeps_its_own_positions():
    rows = [
        # day 1: only SPY dips -> v2 would enter, F2 does not
        _row("2027-01-04", "SPY", 100, 5), _row("2027-01-04", "QQQ", 100, 50),
        # day 2: SPY and QQQ dip -> F2 enters both
        _row("2027-01-05", "SPY", 99, 4), _row("2027-01-05", "QQQ", 98, 6),
        # day 3: SPY back above its 5-day average -> exit; QQQ holds
        _row("2027-01-06", "SPY", 101, 60, sma5=100), _row("2027-01-06", "QQQ", 97, 3),
    ]
    acts = [(r["date"], r["etf"], r["action"]) for r in F.replay_broad(rows)]
    assert acts == [("2027-01-04", "SPY", "none"), ("2027-01-04", "QQQ", "none"),
                    ("2027-01-05", "SPY", "enter"), ("2027-01-05", "QQQ", "enter"),
                    ("2027-01-06", "SPY", "exit"), ("2027-01-06", "QQQ", "hold")]
    assert "Variant F2" in F.report(rows, None)


def test_benchmark_starts_at_the_first_decision_day_close_not_the_day_before():
    # The forward test starts deciding at 15:45 on its first day; the benchmark must not
    # collect that day's move from the prior close (first run, 2026-12-18: +0.43% on day 0).
    daily = pd.DataFrame([{"symbol": e, "t": pd.Timestamp(d).tz_localize(NY), "c": c}
                          for e in F.ETFS for d, c in (("2027-01-01", 100), ("2027-01-04", 110))])
    assert F.benchmark(daily, "2027-01-04") == pytest.approx(0.0)


# ---- V2 put credit spread, priced beside each forward signal (head of desk 2026-12-19) ----


class OptClient(FakeClient):
    """FakeClient plus a put chain priced by Black-Scholes at one vol, quotes = price -/+ 1%."""

    def __init__(self, *a, vol=0.20, expiries=(7, 21, 28), quotes=True, **kw):
        super().__init__(*a, **kw)
        self.vol, self.expiries, self.quotes_ok = vol, expiries, quotes
        self.today = None

    def option_contracts(self, underlying, exp_gte, exp_lte, strike_gte, strike_lte, status):
        base = pd.Timestamp(self.today)
        rows = []
        for dte in self.expiries:
            exp = (base + pd.Timedelta(days=dte)).strftime("%Y-%m-%d")
            if not (pd.Timestamp(exp_gte).normalize() <= pd.Timestamp(exp) <= pd.Timestamp(exp_lte).normalize()):
                continue
            k = 1.0
            while k <= strike_lte:
                if k >= strike_gte:
                    rows.append({"symbol": f"{underlying}{exp}P{k:.0f}", "type": "put", "strike": k, "expiration": exp})
                k += 1.0
        return pd.DataFrame(rows, columns=["symbol", "type", "strike", "expiration"])

    def option_quotes_latest(self, symbols):
        if not self.quotes_ok:
            raise RuntimeError("no options market data on this account")
        rows = []
        for s in symbols:
            und = s[:3]
            exp = pd.Timestamp(s[3:13])
            k = float(s[14:])
            spot = self.minute_px[und]
            T = max((exp - pd.Timestamp(self.today)).days, 1) / 365
            p = F._bs_put(spot, k, T, self.vol)
            rows.append({"symbol": s, "bid": round(p * 0.99, 4), "ask": round(p * 1.01, 4)})
        return pd.DataFrame(rows, columns=["symbol", "bid", "ask"])


def test_v2_pick_nearest_14_30_expiry_30_delta_short_and_097_long():
    cl = client(dip_etfs=("SPY",), price=143.0)
    oc = OptClient(cl.closes, cl.minute_px)
    oc.today = "2027-01-05"
    r = F.price_v2_open(oc, "SPY", 143.0, at("2027-01-05 15:46"))
    assert r["status"] == "priced" and r["expiry"] == "2027-01-26"        # 21 DTE, not 7 or 28
    T = 21 / 365
    deltas = {k: F._bs_put_delta(143.0, k, T, 0.20) for k in range(110, 144)}
    assert float(r["short"]) == min(deltas, key=lambda k: abs(deltas[k] + 0.30))
    assert float(r["long"]) == min((k for k in range(110, int(float(r["short"])))),
                                   key=lambda k: abs(k - float(r["short"]) * 0.97))


def test_v2_pricing_does_not_change_the_futures_decisions(tmp_path):
    a, b = tmp_path / "plain", tmp_path / "opts"
    cl = client(dip_etfs=("SPY",), price=143.0)
    F.step(cl, at("2027-01-05 15:46"), a)
    oc = OptClient(cl.closes, cl.minute_px)
    oc.today = "2027-01-05"
    F.step(oc, at("2027-01-05 15:46"), b)
    assert (a / "decisions.csv").read_text() == (b / "decisions.csv").read_text()
    v2 = F.read_rows(b / F.V2_FILE)
    assert [(r["etf"], r["leg"], r["status"]) for r in v2] == [("SPY", "open", "priced")]


def test_v2_without_option_quotes_is_recorded_not_priced(tmp_path):
    cl = client(dip_etfs=("SPY",), price=143.0)
    oc = OptClient(cl.closes, cl.minute_px, quotes=False)
    oc.today = "2027-01-05"
    res = F.step(oc, at("2027-01-05 15:46"), tmp_path)
    assert res["succeeded"] == 4
    v2 = F.read_rows(tmp_path / F.V2_FILE)
    assert v2[0]["status"] == "not priced" and v2[0]["note"] == "RuntimeError"  # class only, never the message


def test_report_shows_v2_return_on_risk_from_the_recorded_quotes():
    rows = [_row("2027-01-04", "SPY", 100, 50, action="enter"), _row("2027-01-05", "SPY", 102, 50, action="exit")]
    v2 = [{"date": "2027-01-04", "etf": "SPY", "leg": "open", "status": "priced", "expiry": "2027-01-25",
           "short": "97", "long": "94", "short_bid": "1.00", "short_ask": "1.10", "long_bid": "0.40",
           "long_ask": "0.50", "spot": "100", "note": ""},
          {"date": "2027-01-05", "etf": "SPY", "leg": "close", "status": "priced", "expiry": "2027-01-25",
           "short": "97", "long": "94", "short_bid": "0.50", "short_ask": "0.60", "long_bid": "0.20",
           "long_ask": "0.30", "spot": "102", "note": ""}]
    # entry credit: (1.05 - 0.01) - (0.45 + 0.01) = 0.58; exit debit: (0.55 + 0.01) - (0.25 - 0.01) = 0.32
    # P&L = 0.58 - 0.32 - 4 x 0.0065 = 0.234; risk = 3 - 0.58 = 2.42; return on risk = 9.67%
    text = F.report(rows, None, v2)
    assert "+9.67%" in text and "V2 put credit spread" in text
    assert "not priced" in F.report(rows, None, [dict(v2[0], status="not priced", note="x")])


def test_not_priced_reason_never_carries_a_key_header_or_url(tmp_path):
    """Head of desk: the reason is the exception class plus an HTTP status, nothing else."""
    secret = "PKFAKE0123456789SECRET"

    class Leaky(OptClient):
        def option_quotes_latest(self, symbols):
            raise RuntimeError(f"HTTP 403 on https://data.alpaca.markets/v1beta1/options/quotes/latest?"
                               f"symbols=X&apikey={secret} headers={{'APCA-API-KEY-ID': '{secret}'}}")
    cl = client(dip_etfs=("SPY",), price=143.0)
    oc = Leaky(cl.closes, cl.minute_px)
    oc.today = "2027-01-05"
    F.step(oc, at("2027-01-05 15:46"), tmp_path)
    raw = (tmp_path / F.V2_FILE).read_text()
    rows = F.read_rows(tmp_path / F.V2_FILE)
    text = F.report(F.read_rows(tmp_path / "decisions.csv"), None, rows)
    assert secret not in raw and secret not in text
    assert "http" not in rows[0]["note"].lower().replace("http 403", "")
    assert rows[0]["status"] == "not priced" and rows[0]["note"] == "RuntimeError (HTTP 403)"
