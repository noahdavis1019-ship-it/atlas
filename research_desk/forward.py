"""Paper forward test of the RSI(2) index dip-buy on micro index futures (Noah's go-ahead, 2026-12-18).

Backtest: research_desk/qc/edge_rsi2_futures.py (v2, bdb3b53). 2022-12..2026-11: CAGR 14.0%, max DD
12.0%, 166 trades. It beat 0.42x buy-and-hold of the same four ETFs at matched drawdown (~9.3%), but the
lead came mostly from 2026; on 2023..2025H1 it tied (reports/qc_verdicts.md). Forward data decides it.

Rule, unchanged from the backtest: shortly before the close (target 15:45 ET), per ETF, using today's
price as the latest close: if the ETF is above its 200-day average and RSI(2) < 10, go long the matching
micro future at 0.75x the account in notional. Exit at the same time of day when the price is above
the 5-day average, or after 10 sessions. One position per ETF.

Nothing is traded. The repo is the record: every decision, including "nothing to do", is one row
of research_desk/forward/decisions.csv (facts only: prices, averages, RSI, action). Returns are
computed in the report, from those rows, against the 0.42x benchmark from the same first day.
Futures are tracked by their ETF (corr 0.992 per trade in the backtest, swing desk grade 95c4257).
"""
from __future__ import annotations

import csv
import math
import re
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

ETFS = ["SPY", "QQQ", "IWM", "DIA"]
FUTURE = {"SPY": "MES", "QQQ": "MNQ", "IWM": "M2K", "DIA": "MYM"}
RSI_IN = 10        # Connors' entry, as the backtest
TREND = 200        # trend filter: only buy dips in an uptrend, as the backtest
EXIT_SMA = 5
MAX_HOLD = 10
NOTIONAL = 0.75    # per signal, as the backtest; all four at once = 3x the account
BENCH = 0.42       # benchmark exposure = the backtest's average exposure (swing desk grade)
DECIDE_BEFORE_CLOSE = pd.Timedelta(minutes=15)  # 15:45 on a normal day, 12:45 on a half day
# A run before the decision time does nothing (its price is not the 15:45 price the backtest used).
# GitHub's schedule can start late; a run up to 3 h after the close still decides from the
# 15:45 bar rather than losing the day, and is flagged late when it lands too close to the close
# for a person to act on it (TOO_LATE before the close: time to place a futures order).
LATEST = pd.Timedelta(hours=3)
TOO_LATE = pd.Timedelta(minutes=3)

COLUMNS = ["date", "etf", "future", "decided_at", "late", "price", "sma200", "sma5", "rsi2",
           "held_sessions", "action"]


# ---- V2 put credit spread beside each signal (head of desk 2026-12-19): what the vehicle tested in
# qc/edge_rsi2_options.py would have done on the same forward signals. Same rules as V2: nearest
# listed expiry with 14..30 calendar days; short put with Black-Scholes delta nearest -0.30 (IV from
# the mid, r = 5%, no dividends, legs with a bid, an ask and a spread <= 20% of mid); long put at the
# listed strike nearest short x 0.97; fills mid -/+ 10% of the bid-ask, $0.65/contract/side; return
# on risk = P&L / (width - credit). Quotes: Alpaca's latest option quotes at the decision run. When
# the account has no option quotes (or anything fails) the row says "not priced", with the reason.
# Facts only (contracts, bids, asks, spot) go to v2_spreads.csv; the report computes the rest. The
# futures decision logic and decisions.csv are untouched: pricing runs after the decisions are written.
V2_FILE = "v2_spreads.csv"
V2_COLUMNS = ["date", "etf", "leg", "status", "expiry", "short", "long", "short_bid", "short_ask",
              "long_bid", "long_ask", "spot", "note"]
V2_DTE = (14, 30)
V2_DELTA = -0.30
V2_WIDTH = 0.97
V2_BAND = 0.88        # puts from spot x 0.88 to spot, as V2's subscription band
V2_R = 0.05
V2_MAX_SPR = 0.20
V2_SLIP = 0.10
V2_COMM = 0.65 / 100  # per share, per contract per side


def _ncdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def _bs_put(S: float, K: float, T: float, v: float) -> float:
    if T <= 0 or v <= 0:
        return max(K - S, 0.0)
    d1 = (math.log(S / K) + (V2_R + 0.5 * v * v) * T) / (v * math.sqrt(T))
    d2 = d1 - v * math.sqrt(T)
    return K * math.exp(-V2_R * T) * _ncdf(-d2) - S * _ncdf(-d1)


def _bs_put_delta(S: float, K: float, T: float, v: float) -> float:
    d1 = (math.log(S / K) + (V2_R + 0.5 * v * v) * T) / (v * math.sqrt(T))
    return _ncdf(d1) - 1.0


def _put_iv(price: float, S: float, K: float, T: float) -> Optional[float]:
    lo, hi = 1e-4, 5.0
    if T <= 0 or price <= _bs_put(S, K, T, lo) or price >= _bs_put(S, K, T, hi):
        return None
    for _ in range(80):
        m = 0.5 * (lo + hi)
        if _bs_put(S, K, T, m) > price:
            hi = m
        else:
            lo = m
    return 0.5 * (lo + hi)


def _reason(ex: Exception) -> str:
    """What a 'not priced' row may say about a failure: the exception class and, when the message
    has one, the HTTP status. Never the message itself: it can carry a URL query, a request header
    or a key (head of desk, 2026-12-19)."""
    m = re.search(r"\bHTTP (\d{3})\b", str(ex))
    return f"{type(ex).__name__} (HTTP {m.group(1)})" if m else type(ex).__name__


def _v2_row(day: str, etf: str, leg: str, status: str, note: str = "", **kw) -> Dict:
    r = {c: "" for c in V2_COLUMNS}
    r.update({"date": day, "etf": etf, "leg": leg, "status": status, "note": note}, **{k: str(v) for k, v in kw.items()})
    return r


def price_v2_open(client, etf: str, spot: float, now: pd.Timestamp) -> Dict:
    """The V2 spread V2 would have opened on this signal, priced from the latest quotes."""
    day = now.strftime("%Y-%m-%d")
    try:
        today = now.tz_convert("America/New_York").normalize().tz_localize(None)
        k = client.option_contracts(etf, today + pd.Timedelta(days=V2_DTE[0]), today + pd.Timedelta(days=V2_DTE[1]),
                                    round(spot * V2_BAND, 2), round(spot, 2), "active")
        k = k[k["type"] == "put"]
        if k.empty:
            return _v2_row(day, etf, "open", "not priced", "no listed put 14-30 days out", spot=spot)
        exp = min(k["expiration"])
        k = k[k["expiration"] == exp]
        q = client.option_quotes_latest(list(k["symbol"])).set_index("symbol")
        T = max((pd.Timestamp(exp) - today).days, 0) / 365.0
        best = None
        for sym, strike in zip(k["symbol"], k["strike"]):
            if sym not in q.index:
                continue
            b, a = float(q.at[sym, "bid"]), float(q.at[sym, "ask"])
            m = (a + b) / 2
            if not (b > 0 and a > 0 and m > 0 and (a - b) / m <= V2_MAX_SPR):
                continue
            v = _put_iv(m, spot, float(strike), T)
            if v is None:
                continue
            dd = abs(_bs_put_delta(spot, float(strike), T, v) - V2_DELTA)
            if best is None or dd < best[0]:
                best = (dd, sym, float(strike))
        if best is None:
            return _v2_row(day, etf, "open", "not priced", "no put with a usable quote", spot=spot, expiry=exp)
        _, s_sym, ks = best
        strikes = dict(zip(k["strike"].astype(float), k["symbol"]))
        kl = min(strikes, key=lambda x: abs(x - ks * V2_WIDTH))
        l_sym = strikes[kl]
        if l_sym not in q.index:
            return _v2_row(day, etf, "open", "not priced", "no quote on the long leg", spot=spot, expiry=exp)
        return _v2_row(day, etf, "open", "priced", spot=spot, expiry=exp, short=ks, long=kl,
                       short_bid=q.at[s_sym, "bid"], short_ask=q.at[s_sym, "ask"],
                       long_bid=q.at[l_sym, "bid"], long_ask=q.at[l_sym, "ask"],
                       short_sym=s_sym, long_sym=l_sym)
    except Exception as ex:  # no options data on the account, or anything else: recorded, never fatal
        return _v2_row(day, etf, "open", "not priced", _reason(ex), spot=spot)


def price_v2_close(client, opened: Dict, spot: float, now: pd.Timestamp) -> Dict:
    """Quotes, at the exit signal, on the two contracts the open row recorded."""
    day = now.strftime("%Y-%m-%d")
    base = {k: opened.get(k, "") for k in ("expiry", "short", "long", "short_sym", "long_sym")}
    if opened.get("status") != "priced":
        return _v2_row(day, opened["etf"], "close", "not priced", "the open leg was not priced", spot=spot, **base)
    try:
        q = client.option_quotes_latest([opened["short_sym"], opened["long_sym"]]).set_index("symbol")
        return _v2_row(day, opened["etf"], "close", "priced", spot=spot, **base,
                       short_bid=q.at[opened["short_sym"], "bid"], short_ask=q.at[opened["short_sym"], "ask"],
                       long_bid=q.at[opened["long_sym"], "bid"], long_ask=q.at[opened["long_sym"], "ask"])
    except Exception as ex:
        return _v2_row(day, opened["etf"], "close", "not priced", _reason(ex), spot=spot, **base)


def v2_trades(v2: List[Dict]) -> List[Dict]:
    """Pair open / close rows; return on risk at 10% fills, as V2."""
    out, open_ = [], {}
    for r in v2:
        if r["leg"] == "open":
            open_[r["etf"]] = r
        elif r["etf"] in open_:
            o = open_.pop(r["etf"])
            t = {"etf": r["etf"], "entered": o["date"], "exited": r["date"], "expiry": o.get("expiry", ""),
                 "short": o.get("short", ""), "long": o.get("long", ""), "ror": None,
                 "status": "priced" if o["status"] == r["status"] == "priced" else "not priced",
                 "note": o.get("note") or r.get("note", "")}
            if t["status"] == "priced":
                f = lambda x, k: float(x[k])  # noqa: E731
                spr = lambda x, side: f(x, f"{side}_ask") - f(x, f"{side}_bid")  # noqa: E731
                mid = lambda x, side: (f(x, f"{side}_ask") + f(x, f"{side}_bid")) / 2  # noqa: E731
                credit = (mid(o, "short") - V2_SLIP * spr(o, "short")) - (mid(o, "long") + V2_SLIP * spr(o, "long"))
                debit = (mid(r, "short") + V2_SLIP * spr(r, "short")) - (mid(r, "long") - V2_SLIP * spr(r, "long"))
                risk = float(o["short"]) - float(o["long"]) - credit
                t["ror"] = (credit - debit - 4 * V2_COMM) / risk * 100 if risk > 0 else None
            out.append(t)
    for e, o in open_.items():
        out.append({"etf": e, "entered": o["date"], "exited": "open", "expiry": o.get("expiry", ""),
                    "short": o.get("short", ""), "long": o.get("long", ""), "ror": None,
                    "status": o["status"], "note": o.get("note", "")})
    return out


def rsi(x: np.ndarray, n: int = 2) -> float:
    """Wilder RSI, seeded and smoothed exactly as the QC algorithm."""
    d = np.diff(x[-60:])
    up, dn = np.clip(d, 0, None), np.clip(-d, 0, None)
    au, ad = up[:n].mean(), dn[:n].mean()
    for u, w in zip(up[n:], dn[n:]):
        au, ad = (au * (n - 1) + u) / n, (ad * (n - 1) + w) / n
    return 100.0 if ad == 0 else 100 - 100 / (1 + au / ad)


def decide(closes: np.ndarray, price: float, held: Optional[int]) -> Dict:
    """closes: prior daily closes (oldest first); held: sessions held so far, None if flat."""
    c = np.append(closes, price)
    out = {"sma200": float(c[-TREND:].mean()), "sma5": float(c[-EXIT_SMA:].mean()), "rsi2": rsi(c, 2)}
    if held is not None:
        age = held + 1
        out["held_sessions"] = age
        out["action"] = "exit" if (price > out["sma5"] or age >= MAX_HOLD) else "hold"
    else:
        out["held_sessions"] = ""
        out["action"] = "enter" if (price > out["sma200"] and out["rsi2"] < RSI_IN) else "none"
    return out


def read_rows(path: Path) -> List[Dict]:
    if not path.exists():
        return []
    with path.open() as f:
        return list(csv.DictReader(f))


def held_sessions(rows: List[Dict], etf: str) -> Optional[int]:
    """Sessions the open position has been held, from the record; None if flat."""
    mine = [r for r in rows if r["etf"] == etf and r["action"] in ("enter", "hold", "exit")]
    if not mine or mine[-1]["action"] == "exit":
        return None
    last = mine[-1]
    return 0 if last["action"] == "enter" else int(last["held_sessions"])


def step(client, now: pd.Timestamp, root: Path) -> Dict:
    """One scheduled run. Idempotent per day. Returns counters and today's actions."""
    now = pd.Timestamp(now).tz_convert("America/New_York")
    out = {"attempted": 0, "succeeded": 0, "skipped": {}, "actions": []}
    sess = client.session(now.date())
    if sess is None:
        out["skipped"]["no session today"] = 1
        return out
    close = sess["close"]
    decide_at = close - DECIDE_BEFORE_CLOSE
    if now < decide_at:
        out["skipped"]["before the decision window"] = 1
        return out
    if now > close + LATEST:
        out["skipped"]["after the decision window"] = 1
        return out
    path = root / "decisions.csv"
    rows = read_rows(path)
    today = now.strftime("%Y-%m-%d")
    done = {r["etf"] for r in rows if r["date"] == today}
    todo = [e for e in ETFS if e not in done]
    if not todo:
        out["skipped"]["already decided today"] = 1
        return out
    late = now > close - TOO_LATE
    # Prior daily closes (SIP, settled): 400 calendar days covers 200+ sessions.
    daily = client.bars(todo, "1Day", now.normalize() - pd.Timedelta(days=400), now.normalize())
    # Decision price: last IEX minute close at or before the decision time (now, if earlier).
    upto = min(now, decide_at)
    mins = client.recent_bars(todo, "1Min", sess["open"], upto)
    new = []
    for etf in todo:
        out["attempted"] += 1
        try:
            d = daily[(daily["symbol"] == etf) & (daily["t"].dt.date < now.date())]
            m = mins[(mins["symbol"] == etf) & (mins["t"] <= upto)]
            if len(d) < TREND or m.empty:
                out["skipped"][f"{etf}: too little data"] = 1
                continue
            price = float(m["c"].iloc[-1])
            res = decide(d["c"].to_numpy(dtype=float), price, held_sessions(rows, etf))
            new.append({"date": today, "etf": etf, "future": FUTURE[etf],
                        "decided_at": m["t"].iloc[-1].isoformat(), "late": int(late),
                        "price": f"{price:.4f}", "sma200": f"{res['sma200']:.4f}",
                        "sma5": f"{res['sma5']:.4f}", "rsi2": f"{res['rsi2']:.2f}",
                        "held_sessions": res["held_sessions"], "action": res["action"]})
            out["succeeded"] += 1
            if res["action"] in ("enter", "exit"):
                out["actions"].append(new[-1])
        except Exception as ex:  # rule 7: one ETF failing does not stop the others
            out["skipped"][f"{etf}: {type(ex).__name__}"] = 1
    if new:
        root.mkdir(parents=True, exist_ok=True)
        first = not path.exists()
        with path.open("a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS)
            if first:
                w.writeheader()
            w.writerows(new)
        _record_v2(client, out["actions"], now, root, out)
    return out


V2_EXTRA = ["short_sym", "long_sym"]  # contract symbols, so the close prices the same two puts


def _record_v2(client, actions: List[Dict], now: pd.Timestamp, root: Path, out: Dict) -> None:
    """V2 spread rows for today's enter / exit signals. Never touches decisions; never raises."""
    if not actions:
        return
    vpath = root / V2_FILE
    prior = read_rows(vpath) if vpath.exists() else []
    rows = []
    for a in actions:
        try:
            if a["action"] == "enter":
                rows.append(price_v2_open(client, a["etf"], float(a["price"]), now))
            else:
                opened = [r for r in prior + rows if r["etf"] == a["etf"] and r["leg"] == "open"]
                closed = [r for r in prior + rows if r["etf"] == a["etf"] and r["leg"] == "close"]
                if len(opened) > len(closed):
                    rows.append(price_v2_close(client, opened[-1], float(a["price"]), now))
            out["skipped"].update({f"v2 {a['etf']}: not priced": 1} if rows and rows[-1]["status"] != "priced" else {})
        except Exception as ex:  # rule 7: the vehicle record never stops the futures record
            out["skipped"][f"v2 {a['etf']}: {type(ex).__name__}"] = 1
    if rows:
        first = not vpath.exists()
        with vpath.open("a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=V2_COLUMNS + V2_EXTRA, extrasaction="ignore")
            if first:
                w.writeheader()
            w.writerows(rows)


def trades(rows: List[Dict]) -> pd.DataFrame:
    """Pair enter/exit rows into round trips (open ones are marked at their last price)."""
    out, open_ = [], {}
    last_px = {}
    for r in rows:
        last_px[r["etf"]] = (r["date"], float(r["price"]))
        if r["action"] == "enter":
            open_[r["etf"]] = r
        elif r["action"] == "exit" and r["etf"] in open_:
            e = open_.pop(r["etf"])
            out.append({"etf": r["etf"], "entered": e["date"], "exited": r["date"],
                        "entry": float(e["price"]), "exit": float(r["price"]), "open": False})
    for etf, e in open_.items():
        d, px = last_px[etf]
        out.append({"etf": etf, "entered": e["date"], "exited": d, "entry": float(e["price"]),
                    "exit": px, "open": True})
    t = pd.DataFrame(out, columns=["etf", "entered", "exited", "entry", "exit", "open"])
    t["open"] = t["open"].astype(bool)  # an empty frame is object dtype; ~ on it breaks the report
    t["move_pct"] = (t["exit"].astype(float) / t["entry"].astype(float) - 1) * 100
    return t


BROAD_MIN = 2  # F2 "broad dip": >= 2 of the 4 ETFs at RSI(2) < 10 that day. Pre-registered by the
               # swing desk (2026-12-18) and passed in QC (edge_rsi2_futures_f_broad.py): CAGR/DD 1.21
               # vs 1.17, +0.62% vs +0.53% a trade, 148 of 166 trades kept.


def replay_broad(rows: List[Dict]) -> List[Dict]:
    """The F2 variant, replayed from the recorded rows (they hold price, averages and RSI for
    every ETF every day, whatever the v2 position was), with its own positions."""
    out, held = [], {}
    by_day: Dict[str, List[Dict]] = {}
    for r in rows:
        by_day.setdefault(r["date"], []).append(r)
    for day in sorted(by_day):
        dips = sum(1 for r in by_day[day] if float(r["rsi2"]) < RSI_IN)
        for r in by_day[day]:
            e, px = r["etf"], float(r["price"])
            if e in held:
                held[e] += 1
                act = "exit" if (px > float(r["sma5"]) or held[e] >= MAX_HOLD) else "hold"
                if act == "exit":
                    del held[e]
            elif px > float(r["sma200"]) and float(r["rsi2"]) < RSI_IN and dips >= BROAD_MIN:
                act, held[e] = "enter", 0
            else:
                act = "none"
            out.append(dict(r, action=act))
    return out


def benchmark(daily: pd.DataFrame, start: str) -> float:
    """0.42x equal-weight SPY/QQQ/IWM/DIA from the close of `start` (the first decision day), in percent.

    Held at constant weights without monthly rebalancing: over a few months the difference
    is small; the report says so.
    """
    px = daily.pivot_table(index=daily["t"].dt.strftime("%Y-%m-%d"), columns="symbol", values="c")
    px = px[[e for e in ETFS if e in px]].dropna()
    base = px[px.index <= start]  # the first decision is at 15:45 that day: its move before then is not ours
    if base.empty or px.empty:
        return float("nan")
    gross = (px.iloc[-1] / base.iloc[-1] - 1).mean()
    return float(BENCH * gross * 100)


def report(rows: List[Dict], daily: Optional[pd.DataFrame], v2: Optional[List[Dict]] = None) -> str:
    if not rows:
        return "# RSI(2) forward test\n\nNo decisions recorded yet.\n"
    start, last = rows[0]["date"], rows[-1]["date"]
    t = trades(rows)
    done = t[~t["open"]]
    # Strategy: each trade moves the account by 0.75 x the ETF move (simple sum; the backtest
    # compounded, which matters little over a few months).
    strat = float((NOTIONAL * t["move_pct"]).sum())
    tb = trades(replay_broad(rows))
    broad = float((NOTIONAL * tb["move_pct"]).sum())
    bench = benchmark(daily, start) if daily is not None else float("nan")
    days = sorted({r["date"] for r in rows})
    late = sum(1 for r in rows if r["late"] == "1")
    lines = [
        "# RSI(2) forward test (paper, micro index futures tracked by their ETF)",
        "",
        f"Since {start}, through {last}: {len(days)} sessions decided, {late} decision rows late.",
        "",
        "| | value |",
        "|---|---|",
        f"| Strategy, sum of 0.75 x ETF move per trade | {strat:+.2f}% |",
        f"| Variant F2 (enter only when >= {BROAD_MIN} of 4 dip), same sum | {broad:+.2f}% ({len(tb)} trades) |",
        f"| Benchmark, 0.42x equal-weight SPY/QQQ/IWM/DIA held | {bench:+.2f}% |",
        f"| Closed trades | {len(done)} |",
        f"| Closed trades up | {int((done['move_pct'] > 0).sum())} |",
        f"| Open positions | {int(t['open'].sum())} |",
        "",
        "Backtest for comparison: +0.52% ETF move per trade, 73% up, about 41 trades a year.",
        "",
        "## Trades",
        "",
        "| ETF | future | entered | exited | entry | exit | move |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in t.itertuples():
        lines.append(f"| {r.etf} | {FUTURE[r.etf]} | {r.entered} | {'open' if r.open else r.exited} | "
                     f"{r.entry:.2f} | {r.exit:.2f} | {r.move_pct:+.2f}% |")
    if v2:
        vt = v2_trades(v2)
        done_v = [x for x in vt if x["ror"] is not None]
        mean = sum(x["ror"] for x in done_v) / len(done_v) if done_v else float("nan")
        lines += ["", "## V2 put credit spread on the same signals (vehicle check, qc/edge_rsi2_options.py rules)", "",
                  f"Closed and priced: {len(done_v)}, mean return on risk {mean:+.2f}% at 10% fills; "
                  f"not priced: {sum(1 for x in vt if x['status'] != 'priced')}. Quotes: Alpaca's indicative "
                  "option feed at the decision run (delayed on a paper account, so not the live 15:45 market).", "",
                  "| ETF | entered | exited | expiry | short / long put | return on risk |", "|---|---|---|---|---|---|"]
        for x in vt:
            res = f"{x['ror']:+.2f}%" if x["ror"] is not None else (
                "not priced" + (f" ({x['note']})" if x["note"] else "") if x["status"] != "priced" else "open")
            lines.append(f"| {x['etf']} | {x['entered']} | {x['exited']} | {x['expiry']} | "
                         f"{x['short']} / {x['long']} | {res} |")
    return "\n".join(lines) + "\n"


def alert(actions: List[Dict]) -> str:
    """Text for Noah when anything is entered or exited today."""
    out = ["RSI(2) forward test, paper. Today's signals (decided at about 15:45 ET):", ""]
    for a in actions:
        verb = "BUY" if a["action"] == "enter" else "SELL (exit)"
        why = (f"RSI(2) {a['rsi2']} < {RSI_IN}, above the 200-day ({a['sma200']})" if a["action"] == "enter"
               else f"held {a['held_sessions']} sessions; 5-day average {a['sma5']}")
        late = " [decided late]" if a["late"] == 1 else ""
        out.append(f"- {verb} {a['future']} (signal on {a['etf']} at {a['price']}): {why}{late}")
    out += ["", f"Size: {NOTIONAL}x the account in notional per signal. Not traded by anyone; this is the record."]
    return "\n".join(out)
