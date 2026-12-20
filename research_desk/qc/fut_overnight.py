# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: intraday desk, futures overnight / pre-market
# screen and published intraday methods (reports/futures_overnight_prereg_2026-12-20.md, approved by
# head of desk 2026-12-20, with the published-methods addendum). 13 pre-registered rules:
#   O1a/O1b follow / fade the 08:30-08:35 MES move on 08:30 releases, 08:35 -> 09:25
#   O4      sign of ZN 08:30-08:35 -> MES 09:30 -> 10:30 on release days
#   O2a/O2b after a top-quintile US session: Europe (03:00 -> 09:25) follows / reverses Asia (18:00 -> 03:00)
#   O3      after a top-decile US session: fade it 16:00 -> 16:59
#   O5      long MES 18:00 -> next 09:25 (control: the next US session, 09:30 -> 16:00)
#   P1      Zarattini-Aziz-Barbon noise-boundary breakout. Spec source: coordinator recollection of the
#           paper + Concretum summary; NOT verified against the methods section. Bands gap-adjusted:
#           upper = max(open, prior close) x (1 + sigma_k), lower = min(open, prior close) x (1 - sigma_k)
#   P2      Heston-Korajczyk-Sadka same-half-hour sign over the prior 40 sessions, MES + MNQ
#   P3a/P3b Boyarchenko-Larsen-Whelan: long 02:00 -> 04:00 ET; P3b only after a bottom-tercile US session
#   P4a/P4b Baltussen et al.: sign(prior 16:00 -> 15:30) -> 15:30 -> 16:00; P4b on SPY net GEX < 0 only
# Bars: back-adjusted (BACKWARDS_RATIO), open-interest-mapped fronts, extended hours. A bar is keyed
# by its START time in ET. ZN bars are labelled 60 minutes early in QC (08:30 ET release peak at
# 07:30, Jan and Jul 2024: qc/fut_overnight_smoke2.py, qc/fut_clock_smoke3.py), so ZN keys add
# ZN_OFFSET_MIN. CME halt 17:00-18:00 ET (coverage smoke 50593587940). Release days: 08:30 events in
# catalysts/macro_calendar.csv (CPI, NFP, PCE). GEX: market_levels on QC's daily SPY option universe
# at 09:31 (prior close), gamma_quality-flagged sessions excluded. Costs: config.MICRO_COST_BPS
# (MES 0.9, MNQ 0.5; a test pins them). Analysis: futures_event_stats inside QC, runtime statistics.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
from datetime import datetime, timedelta
import math
import statistics
import pandas as pd
from futures_event_stats import analyze
from market_levels import net_gex, gex_universe, gamma_quality, GAMMA_FLAG

START, END = (2023, 11, 15), (2025, 7, 15)   # warm-up for the 14 / 40-session lookbacks
WIN = (pd.Timestamp("2024-01-02"), pd.Timestamp("2025-06-30"))
COST = {"MES": 0.9, "MNQ": 0.5}   # config.MICRO_COST_BPS SPY->MES, QQQ->MNQ
ZN_OFFSET_MIN = 60
RELEASES = "20231208;20231212;20231222;20240105;20240111;20240126;20240202;20240213;20240229;20240308;20240312;20240329;20240405;20240410;20240426;20240503;20240515;20240531;20240607;20240612;20240628;20240705;20240711;20240726;20240802;20240814;20240830;20240906;20240911;20240927;20241004;20241010;20241031;20241101;20241113;20241127;20241206;20241211;20241220;20250110;20250115;20250131;20250207;20250212;20250228;20250307;20250312;20250328;20250404;20250410;20250430;20250502;20250513;20250530;20250606;20250611;20250627;20250703;20250715"
N = 390
OFF = {(0, 0), (2, 0), (3, 0), (4, 0), (8, 29), (8, 30), (8, 34), (8, 35), (9, 25), (16, 0), (16, 59), (18, 0)}
ZN_KEEP = {(8, 29), (8, 34)}
P1_LOOK, P2_LOOK = 14, 40
RULES = ["O1a", "O1b", "O4", "O2a", "O2b", "O3", "O5", "P1", "P2", "P3a", "P3b", "P4a", "P4b"]


def bps(a, b):
    return (b / a - 1) * 1e4 if a and b and a == a and b == b else float("nan")


def sgn(x):
    return 0 if x != x or x == 0 else (1 if x > 0 else -1)


class FutOvernight(QCAlgorithm):
    def initialize(self):
        self.set_start_date(*START)
        self.set_end_date(*END)
        self.set_cash(100_000)
        tk = {"MES": Futures.Indices.MICRO_SP_500_E_MINI, "MNQ": Futures.Indices.MICRO_NASDAQ_100_E_MINI,
              "ZN": Futures.Financials.Y_10_TREASURY_NOTE}
        self.sym = {n: self.add_future(t, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.BACKWARDS_RATIO,
                                       data_mapping_mode=DataMappingMode.OPEN_INTEREST, contract_depth_offset=0,
                                       extended_market_hours=True).symbol for n, t in tk.items()}
        self.spy = self.add_equity("SPY", Resolution.DAILY).symbol
        self.schedule.on(self.date_rules.every_day(self.spy), self.time_rules.at(9, 31), self.gex)
        self.px = {"MES": {}, "MNQ": {}, "ZN": {}}
        self.gexd = {}
        self.cnt = {}

    def _c(self, k):
        self.cnt[k] = self.cnt.get(k, 0) + 1

    def on_data(self, slice):
        for name, s in self.sym.items():
            if not slice.bars.contains_key(s):
                continue
            b = slice.bars[s]
            t = b.time + timedelta(minutes=ZN_OFFSET_MIN) if name == "ZN" else b.time
            hm = (t.hour, t.minute)
            rth = (9, 30) <= hm < (16, 0)
            if (name == "ZN" and hm in ZN_KEEP) or (name != "ZN" and (rth or hm in OFF)):
                self.px[name][t.replace(second=0, microsecond=0)] = (float(b.open), float(b.close), float(b.high),
                                                                    float(b.low), float(b.volume))

    def gex(self):
        """Net GEX sign at the prior close and the agreed data-quality flag (shared definitions)."""
        d = self.time.date()
        try:
            rows = list(self.option_chain(self.spy))
        except Exception:
            return self._c("option_chain_error")
        spot = next((float(c.underlying_last_price) for c in rows if getattr(c, "underlying_last_price", 0)), 0.0)
        prev = self.securities[self.spy].exchange.hours.get_previous_trading_day(datetime(d.year, d.month, d.day)).date()
        if not spot:
            return self._c("no_spot")
        chain, q = [], []
        for c in rows:
            days = (c.expiry.date() - d).days
            iv, oi = getattr(c, "implied_volatility", None), getattr(c, "open_interest", None)
            if days < 0 or not iv:
                continue
            t = (c.expiry.date() - prev).days / 365.0
            chain.append({"right": "C" if c.right == OptionRight.CALL else "P", "strike": float(c.strike), "t": t,
                          "iv": float(iv), "oi": float(oi or 0), "days": days})
            if days <= 7:
                g = getattr(c, "greeks", None)
                q.append({"strike": float(c.strike), "t": t, "iv": float(iv),
                          "qc_gamma": float(g.gamma or 0) if g is not None else 0.0})
        gq = gamma_quality(q, spot)
        uni = gex_universe(chain, spot)
        flag = gq is None or gq > GAMMA_FLAG or not uni
        self.gexd[d] = (net_gex(uni, spot) if uni else float("nan"), flag)

    # ------------------------------------------------------------------ rows
    def rth(self, name, d):
        """Arrays o, c, h, l, v for RTH minute k = 0..389 of session date d (NaN where missing)."""
        base = datetime(d.year, d.month, d.day, 9, 30)
        out = {x: [float("nan")] * N for x in "ochl"} | {"v": [0.0] * N}
        P = self.px[name]
        for k in range(N):
            b = P.get(base + timedelta(minutes=k))
            if b:
                out["o"][k], out["c"][k], out["h"][k], out["l"][k], out["v"][k] = b
        return out

    def at(self, name, dt, field=0):
        b = self.px[name].get(dt)
        return b[field] if b else float("nan")

    def build_rows(self):
        mes = self.px["MES"]
        sessions = sorted({t.date() for t in mes if (t.hour, t.minute) == (9, 30)})
        rel = {pd.Timestamp(x).date() for x in RELEASES.split(";")}
        R = {}
        A = {d: self.rth("MES", d) for d in sessions}
        AQ = {d: self.rth("MNQ", d) for d in sessions}
        for d in sessions:
            R[d] = bps(A[d]["o"][0], A[d]["c"][N - 1])
        rs = [v for v in R.values() if v == v]
        absr = sorted(abs(x) for x in rs)
        q80 = absr[int(0.8 * (len(absr) - 1))]
        q90 = absr[int(0.9 * (len(absr) - 1))]
        q33 = sorted(rs)[int((len(rs) - 1) / 3)]
        eighteen = sorted(t for t in mes if (t.hour, t.minute) == (18, 0))
        rows = []
        add = lambda rule, d, g, c, ctl, grp=None: rows.append(  # noqa: E731
            {"rule": rule, "date": pd.Timestamp(d), "gross": g, "cost": c, "ctl": ctl, "group": grp})
        dt = lambda d, h, m: datetime(d.year, d.month, d.day, h, m)  # noqa: E731
        for i, d in enumerate(sessions):
            wd = d.weekday()
            a = A[d]
            # O1 / O4: 08:30 releases (control: non-release weekdays)
            mv = bps(self.at("MES", dt(d, 8, 29), 1), self.at("MES", dt(d, 8, 34), 1))
            if mv == mv and mv != 0:
                g = sgn(mv) * bps(self.at("MES", dt(d, 8, 35)), self.at("MES", dt(d, 9, 25)))
                if g == g:
                    add("O1a", d, g, COST["MES"], d not in rel)
                    add("O1b", d, -g, COST["MES"], d not in rel)
            zmv = bps(self.at("ZN", dt(d, 8, 29), 1), self.at("ZN", dt(d, 8, 34), 1))
            if zmv == zmv and zmv != 0:
                g = sgn(zmv) * bps(a["o"][0], a["o"][60])
                if g == g:
                    add("O4", d, g, COST["MES"], d not in rel)
            # P1 noise-boundary breakout (needs P1_LOOK prior sessions)
            if i >= P1_LOOK:
                prior = [A[x] for x in sessions[i - P1_LOOK:i]]
                g, n = self.p1_day(a, prior, A[sessions[i - 1]]["c"][N - 1])
                if n:
                    add("P1", d, g, COST["MES"] * n, False)
                if a["o"][30] == a["o"][30]:
                    add("P1", d, bps(a["o"][30], a["c"][N - 1]), COST["MES"], True)
            # P2 same-half-hour periodicity, MES and MNQ
            if i >= P2_LOOK:
                for name, AA in (("MES", A), ("MNQ", AQ)):
                    today = AA[d]
                    past = [AA[x] for x in sessions[i - P2_LOOK:i]]
                    for j in range(13):
                        k0, k1 = 30 * j, 30 * j + 29
                        hist = [bps(p["o"][k0], p["c"][k1]) for p in past]
                        hist = [x for x in hist if x == x]
                        r = bps(today["o"][k0], today["c"][k1])
                        if len(hist) >= 20 and r == r:
                            add("P2", d, sgn(statistics.mean(hist)) * r, COST[name], False)
                            add("P2", d, r, COST[name], True)
            # P4 last-30-minute momentum
            if i >= 1:
                pc = A[sessions[i - 1]]["c"][N - 1]
                side = sgn(bps(pc, a["c"][359]))
                g = side * bps(a["o"][360], a["c"][N - 1])
                if g == g and side:
                    add("P4a", d, g, COST["MES"], False)
                    add("P4a", d, bps(a["o"][360], a["c"][N - 1]), COST["MES"], True)
                    gx = self.gexd.get(d)
                    if gx and not gx[1] and gx[0] == gx[0]:
                        add("P4b", d, g, COST["MES"], gx[0] >= 0)
                    else:
                        self._c("p4b_no_gex")
            # sessions after d: O2, O3, O5, P3 (need the next session)
            if i + 1 >= len(sessions):
                continue
            n1 = sessions[i + 1]
            r = R[d]
            e18 = next((t for t in eighteen if dt(d, 16, 0) < t < dt(n1, 9, 30)), None)
            o18 = self.at("MES", e18) if e18 else float("nan")
            o3, o925 = self.at("MES", dt(n1, 3, 0)), self.at("MES", dt(n1, 9, 25))
            asia, europe = bps(o18, o3), bps(o3, o925)
            if asia == asia and europe == europe and asia != 0 and r == r:
                big = abs(r) >= q80
                add("O2a", n1, sgn(asia) * europe, COST["MES"], not big)
                add("O2b", n1, -sgn(asia) * europe, COST["MES"], not big)
            g3 = -sgn(r) * bps(self.at("MES", dt(d, 16, 0)), self.at("MES", dt(d, 16, 59)))
            if g3 == g3 and sgn(r):
                add("O3", d, g3, COST["MES"], abs(r) < q90)
            ov = bps(o18, o925)
            if ov == ov:
                add("O5", n1, ov, COST["MES"], False)
                if R.get(n1) == R.get(n1):
                    add("O5", n1, R[n1], COST["MES"], True)
            p3 = bps(self.at("MES", dt(n1, 2, 0)), self.at("MES", dt(n1, 4, 0)))
            pre = bps(self.at("MES", dt(n1, 0, 0)), self.at("MES", dt(n1, 2, 0)))
            if p3 == p3:
                add("P3a", n1, p3, COST["MES"], False)
                if r == r:
                    add("P3b", n1, p3, COST["MES"], r > q33)
            if pre == pre:
                add("P3a", n1, pre, COST["MES"], True)
        return [x for x in rows if WIN[0] <= x["date"] <= WIN[1]]

    @staticmethod
    def p1_day(a, prior, prior_close=None):
        """One session of the noise-boundary breakout. Returns (sum of trade bps, number of trades).
        Bands: upper anchored at max(open, prior close), lower at min(open, prior close) (gap adjusted)."""
        o0 = a["o"][0]
        if o0 != o0:
            return 0.0, 0
        pc = prior_close if prior_close is not None and prior_close == prior_close else o0
        up_anchor, lo_anchor = max(o0, pc), min(o0, pc)
        sig = []
        for k in range(N):
            m = [abs(p["c"][k] / p["o"][0] - 1) for p in prior if p["o"][0] == p["o"][0] and p["c"][k] == p["c"][k]]
            sig.append(statistics.mean(m) if m else float("nan"))
        pv = cv = 0.0
        pos, entry, total, n = 0, None, 0.0, 0
        for k in range(N):
            if k >= 30 and k % 30 == 0 and k <= 360 and a["o"][k] == a["o"][k]:
                p, s = a["c"][k - 1], sig[k - 1]
                vwap = pv / cv if cv else float("nan")
                if p == p and s == s:
                    ub, lb = up_anchor * (1 + s), lo_anchor * (1 - s)
                    if pos == 1 and p < max(ub, vwap if vwap == vwap else ub):
                        total += bps(entry, a["o"][k]); n += 1; pos = 0
                    elif pos == -1 and p > min(lb, vwap if vwap == vwap else lb):
                        total -= bps(entry, a["o"][k]); n += 1; pos = 0
                    if pos == 0 and p > ub:
                        pos, entry = 1, a["o"][k]
                    elif pos == 0 and p < lb:
                        pos, entry = -1, a["o"][k]
            if a["c"][k] == a["c"][k] and a["v"][k] > 0:
                pv += (a["h"][k] + a["l"][k] + a["c"][k]) / 3 * a["v"][k]
                cv += a["v"][k]
        last = next((x for x in reversed(a["c"]) if x == x), float("nan"))
        if pos and entry:
            total += pos * bps(entry, last); n += 1
        return total, n

    def on_end_of_algorithm(self):
        rows = self.build_rows()
        self.set_runtime_statistic("counts", ",".join(f"{k}={v}" for k, v in sorted(self.cnt.items())) or "none")
        self.set_runtime_statistic("gex_days", f"{len(self.gexd)} flagged={sum(1 for v in self.gexd.values() if v[1])}")
        for i, line in enumerate(analyze(rows, RULES)):
            self.log(line)
            self.set_runtime_statistic(f"L{i:02d}", line[:190])
