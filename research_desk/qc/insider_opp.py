# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: INS-OPP, SEC Form 4 opportunistic insider purchases,
# long 20 sessions (swing desk). Pre-registered with the head of desk, approved 2026-12-22 07:21 UTC at 021391c;
# this header and bar committed before any run.
# Published anchors: Lakonishok & Lee (2001); Cohen, Malloy & Pomorski (2012), "opportunistic" insiders (routine =
#   a trade in the same calendar month in each of the 3 prior years; opportunistic = traded each year, not routine).
# Entries (built by research_desk/insiders.py from SEC Insider Transactions Data Sets; catalysts/insider_buys.csv):
#   tight set (prior close >= $20, ADV20 >= $50M) on the usable date = the first session after the FILING date;
#   one entry per name per 20 sessions; discovery 2024-01..2025-06.
#   INS-OPP (primary): any opportunistic buy that day, 85 entries, 50 names.
#   T1 (tweak): >= 2 different owners on SEPARATE filings within 30 days, 82 entries.
#   T2 (tweak): a CEO or CFO bought >= $100k, 60 entries.
#   Tweaks are judged only if INS-OPP fails, then each needs t >= 3.
# Return: open on the entry date -> close 19 sessions later (20 sessions held), daily bars, minus 10 bps.
# CONTROL (head of desk: same window, QC bars only): for each name, every session from 2024-01-01 to 2025-06-30
#   at which the same tight filter holds, the same open -> close-19 window, minus 10 bps. Excess per entry = its
#   return minus that name's mean control return.
# BAR (pre-registered), per rule: n >= 30; mean excess > 0; t >= 2 clustered by entry week; both halves > 0
#   (entries ..2024-09-30 / 2024-10-01..); drop-one-name leaves the mean excess > 0; no name supplies more than 25%
#   of the summed excess (judged when the sum is positive). Per-name n and excess reported.
# Overlap (head of desk): 85 of 85 INS-OPP entries are filings in the event desk's ev_form4_buy family; 31 of 85
#   were in its pruned cluster node E-form4_buy-d5-L.1 (counted locally, ET filing dates).
# Vehicle (call debit spread, edge_rsi2_options V1 code) only after a stock-level pass.
# Window 2024-01..2025-06 (+20 sessions of exit). Runtime statistics only. Research only: never on Atlas.
from AlgorithmImports import *
import math, statistics

RULES = {"OPP": "ADBE:20250324;ADSK:20241002;AKAM:20250228;ALLE:20240227;ALLE:20240731;ALLE:20241205;ALLE:20250224;AON:20240830;APTV:20240913;BSX:20250214;CAT:20240227;CAT:20240507;CAT:20240906;CAT:20241206;CAT:20250206;CAT:20250506;CB:20250611;CCI:20250513;CDW:20240806;CINF:20240502;CINF:20241206;CME:20250121;CME:20250328;CME:20250627;CMI:20250519;COHR:20240905;CRL:20250224;CRM:20240606;CVS:20240503;CVS:20250220;DOW:20250212;ECL:20240508;ECL:20240807;ECL:20250512;EL:20241118;EL:20250210;EQR:20250327;FANG:20241218;FDX:20241227;GL:20240429;GS:20250421;HOOD:20250618;INTC:20240131;INTC:20240502;INTC:20241107;ITW:20250605;J:20250311;J:20250513;KEYS:20240531;KEYS:20250603;KMB:20240131;MGM:20240807;MRNA:20250305;MRVL:20240625;MRVL:20241016;NKE:20240702;NKE:20250408;OXY:20240206;OXY:20240610;OXY:20241220;OXY:20250212;PNC:20250523;PODD:20240830;ROK:20240213;SCHW:20240722;SNPS:20240328;SPG:20240103;SPG:20240403;SPG:20240703;SPG:20250403;SWKS:20240503;TDG:20240510;TFC:20240726;TFC:20241129;TKO:20240412;TKO:20241002;TKO:20241216;TKO:20250123;TKO:20250605;TPL:20240403;TPL:20250305;TPL:20250402;TPL:20250501;TSLA:20250429;VRSN:20241220", "T1": "AFL:20240208;ALLE:20240731;AMCR:20250218;BEN:20240903;BLDR:20250530;BMY:20250224;BX:20240222;CAT:20240523;CAT:20250509;CCI:20240507;CDW:20240806;CHD:20250515;CINF:20240502;CMI:20240528;CNC:20241114;CNC:20241218;COP:20241223;CRL:20250224;CRM:20240625;CVS:20240503;D:20240308;DAL:20250414;DLTR:20240403;DLTR:20250417;DOW:20241217;ED:20240109;ED:20240208;ED:20240308;ED:20240507;EG:20240213;EL:20241118;EL:20250210;ETN:20240906;FDX:20250110;FIS:20240119;GL:20240429;GL:20240529;HII:20250228;HUBB:20240508;IFF:20250307;IFF:20250516;KDP:20240306;KKR:20250528;LNT:20240221;LUV:20241003;LUV:20250317;LUV:20250501;MGM:20240807;MPC:20250314;MRK:20250210;MRNA:20250305;MSCI:20240429;NSC:20240603;NSC:20240806;NSC:20241028;NSC:20241216;PNC:20250523;PRU:20250324;RF:20250314;RSG:20240607;SCHW:20240722;SPG:20240103;SPG:20240403;SPG:20240703;SPG:20241002;SPG:20250103;SPG:20250403;SRE:20250310;TDG:20240510;TKO:20240412;TKO:20241216;TKO:20250123;TKO:20250311;TKO:20250605;TPL:20240102;TPL:20240403;TPL:20250227;TPL:20250327;UNH:20250519;VRSN:20250602;WY:20240917;WYNN:20250221", "T2": "ADBE:20250324;AKAM:20240515;AKAM:20250228;ALLE:20240227;ALLE:20240731;ALLE:20241205;AMAT:20250408;AMCR:20250213;APTV:20240913;BBY:20250314;BEN:20240827;BMY:20250224;CHD:20250515;CHTR:20240208;CNC:20241111;CRL:20250224;CSGP:20241029;D:20240305;DLTR:20240403;DLTR:20250417;DOW:20241217;DVN:20240305;EG:20240213;EG:20250616;EXE:20250306;FDX:20250110;GL:20240521;GM:20240730;HUM:20250519;IFF:20250306;IFF:20250512;INTC:20240131;INTC:20240502;INTC:20241107;JBHT:20240430;KDP:20240306;LDOS:20240806;LULU:20240906;MGM:20240807;MGM:20250310;MRNA:20250305;MRVL:20241016;MSCI:20240429;MSCI:20241210;MSCI:20250226;ODFL:20250305;PPG:20240510;RCL:20240807;ROK:20240213;ROK:20241113;SCHW:20240722;SWKS:20240503;SWKS:20250228;TFC:20240726;TFC:20241129;TKO:20240412;TKO:20241216;TKO:20250123;ULTA:20250325;UNH:20250519"}
HOLD = 19          # exit at the close 19 sessions after the entry day: 20 sessions held
COST = 0.0010
PRICE_MIN, ADV_MIN = 20.0, 50e6
LO, HI = date(2024, 1, 1), date(2025, 6, 30)
H1_END = date(2024, 9, 30)


def _d(s):
    return date(int(s[:4]), int(s[4:6]), int(s[6:8]))


class InsiderOpp(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2025, 8, 15)
        self.set_end_date(2025, 8, 15)
        self.set_cash(100_000)
        self.rules = {k: [(t.split(":")[0], _d(t.split(":")[1])) for t in v.split(";")] for k, v in RULES.items()}
        self.syms = {}
        for s in sorted({s for v in self.rules.values() for s, _ in v}):
            try:
                self.syms[s] = self.add_equity(s, Resolution.DAILY).symbol
            except Exception as ex:
                self.debug(f"no equity {s}: {ex}")

    def _bars(self, s):
        h = self.history(self.syms[s], datetime(2023, 11, 1), datetime(2025, 8, 15), Resolution.DAILY)
        if h is None or h.empty:
            return None
        idx = [(t[-1] if isinstance(t, tuple) else t) for t in h.index]
        days = [(x - timedelta(days=1)).date() if (x.hour == 0 and x.minute == 0) else x.date() for x in idx]
        return days, h["open"].tolist(), h["close"].tolist(), h["volume"].tolist()

    @staticmethod
    def _cell(xs):
        if len(xs) < 3:
            return {"n": len(xs)}
        vals = [v for _, v in xs]
        n, m = len(vals), sum(vals) / len(vals)
        wk = {}
        for d, v in xs:
            k = d.isocalendar()[:2]
            wk[k] = wk.get(k, 0.0) + (v - m)
        g = len(wk)
        se = math.sqrt(sum(u * u for u in wk.values()) * g / max(g - 1, 1)) / n if g > 1 else float("nan")
        avg = lambda a: sum(a) / len(a) if a else float("nan")
        return {"n": n, "mean": m, "t": m / se if se and se > 0 else float("nan"), "weeks": g,
                "h1": avg([v for d, v in xs if d <= H1_END]), "h2": avg([v for d, v in xs if d > H1_END])}

    def on_end_of_algorithm(self):
        bars, miss = {}, 0
        for s in self.syms:
            b = self._bars(s)
            if b:
                bars[s] = b
        def ret(s, i):
            days, o, c, v = bars[s]
            if i + HOLD >= len(days) or o[i] <= 0:
                return None
            return c[i + HOLD] / o[i] - 1 - COST
        ctrl = {}
        for s, (days, o, c, v) in bars.items():
            xs = []
            for i in range(21, len(days)):
                if not (LO <= days[i] <= HI):
                    continue
                pc = c[i - 1]
                adv = sum(c[j] * v[j] for j in range(i - 20, i)) / 20
                if pc >= PRICE_MIN and adv >= ADV_MIN:
                    r = ret(s, i)
                    if r is not None:
                        xs.append(r)
            ctrl[s] = (sum(xs) / len(xs), len(xs)) if xs else (None, 0)
        verdicts = []
        for rule, entries in self.rules.items():
            rows = []
            for s, d in entries:
                if s not in bars or ctrl[s][0] is None:
                    miss += 1; continue
                days = bars[s][0]
                if d not in days:
                    miss += 1; continue
                r = ret(s, days.index(d))
                if r is None:
                    miss += 1; continue
                rows.append({"s": s, "d": d, "ret": r, "ex": r - ctrl[s][0]})
            c = self._cell([(x["d"], x["ex"]) for x in rows])
            by = {}
            for x in rows:
                by.setdefault(x["s"], []).append(x["ex"])
            tot = sum(x["ex"] for x in rows)
            drop = min((sum(x["ex"] for x in rows if x["s"] != s) / max(1, sum(1 for x in rows if x["s"] != s)))
                       for s in by) if by else float("nan")
            share = max(sum(v) / tot for v in by.values()) if tot > 0 else float("nan")
            ok = (c.get("n", 0) >= 30 and c["mean"] > 0 and c["t"] >= 2 and c["h1"] > 0 and c["h2"] > 0
                  and drop > 0 and tot > 0 and share <= 0.25)
            raw = sum(x["ret"] for x in rows) / len(rows) if rows else float("nan")
            if c.get("n", 0) >= 3:
                self.set_runtime_statistic(f"{rule}.excess", f"n={c['n']} mean={c['mean']*100:+.2f}% t_wk={c['t']:.2f}/"
                                           f"{c['weeks']}w h1={c['h1']*100:+.2f}% h2={c['h2']*100:+.2f}% raw={raw*100:+.2f}%")
            self.set_runtime_statistic(f"{rule}.concentration", f"drop-one min mean={drop*100:+.2f}% "
                                       f"max name share={share:.0%} names={len(by)}")
            top = sorted(by.items(), key=lambda kv: -abs(sum(kv[1])))[:5]
            self.set_runtime_statistic(f"{rule}.top_names", " ".join(f"{s}:n{len(v)}:{sum(v)/len(v)*100:+.1f}%" for s, v in top))
            verdicts.append(f"{rule}={'PASS' if ok else 'FAIL'}")
        allc = [m for m, n in ctrl.values() if m is not None]
        self.set_runtime_statistic("control", f"names={len(allc)} mean of name means={sum(allc)/len(allc)*100:+.2f}%")
        self.set_runtime_statistic("BAR", " ".join(verdicts) + " (T1/T2 count only if OPP fails, then need t >= 3)")
        self.set_runtime_statistic("missing_entries", str(miss))
