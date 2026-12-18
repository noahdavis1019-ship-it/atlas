# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: event desk pre-registration test 2
# (reports/strategy_drafts/EV-options-preregistration.md, approved 2026-12-18).
# SPY/QQQ short-dated straddles around macro releases, vs non-event days as the control.
#   ovn   (CPI / NFP / PCE, 08:30 ET): decide at the prior session's 15:55 with options expiring
#         on the release day; exit at the release day's 15:55.
#   intra (FOMC, statement 14:00 ET): decide at 13:30 on the statement day with 0DTE options;
#         exit at 15:55.
# Structures, both reported: FLY short iron butterfly (short ATM straddle, wings at +/- 2 x implied)
# and STR long ATM straddle. Implied = ATM straddle mid / spot. Returns on max risk (FLY) or debit (STR).
# Control: the same timing and structures on every non-event day. Fills: mid +/- 25% of the
# spread per leg both ways, $0.65/contract/side; skip a structure if a leg has no bid or a
# spread > 20% of mid at entry. t is clustered by decision day (SPY and QQQ move together).
# Window: discovery 2024-01-02..2025-06-30 only (the calendar starts in 2024); ENDS 2025-06-30.
# Dates: catalysts/macro_calendar.csv (BLS, BEA, federalreserve.gov), embedded below.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import math, statistics

EVENTS = "20240105nfp;20240111cpi;20240126pce;20240131fomc;20240202nfp;20240213cpi;20240229pce;20240308nfp;20240312cpi;20240320fomc;20240329pce;20240405nfp;20240410cpi;20240426pce;20240501fomc;20240503nfp;20240515cpi;20240531pce;20240607nfp;20240612cpi;20240612fomc;20240628pce;20240705nfp;20240711cpi;20240726pce;20240731fomc;20240802nfp;20240814cpi;20240830pce;20240906nfp;20240911cpi;20240918fomc;20240927pce;20241004nfp;20241010cpi;20241031pce;20241101nfp;20241107fomc;20241113cpi;20241127pce;20241206nfp;20241211cpi;20241218fomc;20241220pce;20250110nfp;20250115cpi;20250129fomc;20250131pce;20250207nfp;20250212cpi;20250228pce;20250307nfp;20250312cpi;20250319fomc;20250328pce;20250404nfp;20250410cpi;20250430pce;20250502nfp;20250507fomc;20250513cpi;20250530pce;20250606nfp;20250611cpi;20250618fomc;20250627pce"
WING_MULT = 2.0
SLIP, COMM, MAX_SPR = 0.25, 0.65 / 100, 0.20
CRASH = (date(2025, 3, 1), date(2025, 4, 30))
H1_END = date(2024, 9, 30)


def buy_px(s):
    return (s.bid_price + s.ask_price) / 2 + SLIP * (s.ask_price - s.bid_price)


def sell_px(s):
    return (s.bid_price + s.ask_price) / 2 - SLIP * (s.ask_price - s.bid_price)


def leg_ok(s):
    mid = (s.bid_price + s.ask_price) / 2
    return s.bid_price > 0 and s.ask_price > 0 and mid > 0 and (s.ask_price - s.bid_price) / mid <= MAX_SPR


class EvIndexEvents(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2024, 1, 2)
        self.set_end_date(2025, 6, 30)
        self.set_cash(1_000_000)
        self.ev = {}
        for tok in EVENTS.split(";"):
            self.ev[date(int(tok[:4]), int(tok[4:6]), int(tok[6:8]))] = tok[8:]
        self.und = [self.add_equity(t, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
                    for t in ("SPY", "QQQ")]
        self.spy = self.und[0]
        self.pend = {"ovn": [], "intra": []}
        self.open = []
        self.rows = []
        self.skips = {}
        t, dr = self.time_rules, self.date_rules.every_day(self.spy)
        self.schedule.on(dr, t.at(13, 10), lambda: self.atm("intra"))
        self.schedule.on(dr, t.at(13, 20), lambda: self.wings("intra"))
        self.schedule.on(dr, t.at(13, 30), lambda: self.enter("intra"))
        self.schedule.on(dr, t.before_market_close(self.spy, 30), lambda: self.atm("ovn"))
        self.schedule.on(dr, t.before_market_close(self.spy, 15), lambda: self.wings("ovn"))
        self.schedule.on(dr, t.before_market_close(self.spy, 5), self.close_and_enter)

    def _skip(self, why):
        self.skips[why] = self.skips.get(why, 0) + 1

    def _next_day(self, d):
        return self.securities[self.spy].exchange.hours.get_next_trading_day(datetime(d.year, d.month, d.day)).date()

    def atm(self, kind):
        today = self.time.date()
        exp_day = today if kind == "intra" else self._next_day(today)
        label = self.ev.get(exp_day, "none")
        if kind == "intra" and label not in ("fomc", "none"):
            label = "other"
        if kind == "ovn" and label == "fomc":
            label = "other"
        self.pend[kind] = []
        for u in self.und:
            spot = self.securities[u].price
            chain = self.option_chain_provider.get_option_contract_list(u, self.time)
            same = [c for c in chain if c.id.date.date() == exp_day]
            if not same or not spot:
                self._skip(f"{kind}_no_expiry")
                continue
            ks = sorted({c.id.strike_price for c in same})
            k = min(ks, key=lambda x: abs(x - spot))
            legs = {("c" if c.id.option_right == OptionRight.CALL else "p"): c for c in same if c.id.strike_price == k}
            if len(legs) < 2:
                continue
            for c in legs.values():
                self.add_option_contract(c, Resolution.MINUTE)
            self.pend[kind].append({"u": u, "kind": kind, "label": label, "dec": today, "exit": exp_day,
                                    "legs": legs, "same": same, "ks": ks})

    def wings(self, kind):
        for e in self.pend[kind]:
            c, p = self.securities[e["legs"]["c"]], self.securities[e["legs"]["p"]]
            spot = self.securities[e["u"]].price
            if not (leg_ok(c) and leg_ok(p)) or not spot:
                e["im"] = None
                continue
            im = ((c.bid_price + c.ask_price) / 2 + (p.bid_price + p.ask_price) / 2) / spot
            e["im"], e["spot"] = im, spot
            up = [x for x in e["ks"] if x > e["legs"]["c"].id.strike_price]
            dn = [x for x in e["ks"] if x < e["legs"]["p"].id.strike_price]
            if not up or not dn:
                continue
            kc = min(up, key=lambda x: abs(x - spot * (1 + WING_MULT * im)))
            kp = min(dn, key=lambda x: abs(x - spot * (1 - WING_MULT * im)))
            for key, kk, r in (("lc", kc, OptionRight.CALL), ("lp", kp, OptionRight.PUT)):
                m = [x for x in e["same"] if x.id.strike_price == kk and x.id.option_right == r]
                if m:
                    e["legs"][key] = m[0]
                    self.add_option_contract(m[0], Resolution.MINUTE)

    def enter(self, kind):
        for e in self.pend[kind]:
            if not e.get("im"):
                self._skip(f"{kind}_atm_quote")
                continue
            L = {k: self.securities[v] for k, v in e["legs"].items()}
            if all(k in L and leg_ok(L[k]) for k in ("c", "p", "lc", "lp")):
                credit = sell_px(L["c"]) + sell_px(L["p"]) - buy_px(L["lc"]) - buy_px(L["lp"]) - 4 * COMM
                kc, kp = e["legs"]["lc"].id.strike_price, e["legs"]["lp"].id.strike_price
                k0 = e["legs"]["c"].id.strike_price
                risk = max(kc - k0, k0 - kp) - credit
                if credit > 0 and risk > 0:
                    e["fly_credit"], e["fly_risk"] = credit, risk
            if leg_ok(L["c"]) and leg_ok(L["p"]):
                e["str_debit"] = buy_px(L["c"]) + buy_px(L["p"]) + 2 * COMM
            self.open.append(e)
        self.pend[kind] = []

    def _intr(self, e, key):
        c = e["legs"][key]; spot = self.securities[e["u"]].price; k = c.id.strike_price
        return max(spot - k, 0.0) if c.id.option_right == OptionRight.CALL else max(k - spot, 0.0)

    def _sell(self, e, key):
        s = self.securities[e["legs"][key]]
        return sell_px(s) if (s.bid_price > 0 or s.ask_price > 0) else self._intr(e, key)

    def _buy(self, e, key):
        s = self.securities[e["legs"][key]]
        return buy_px(s) if s.ask_price > 0 else self._intr(e, key)

    def close_and_enter(self):
        today = self.time.date()
        still = []
        for e in self.open:
            if e["exit"] != today:
                still.append(e)
                continue
            r = {"kind": e["kind"], "label": e["label"], "dec": e["dec"], "fly": None, "str": None,
                 "ri": abs(self.securities[e["u"]].price / e["spot"] - 1) / e["im"]}
            if e.get("fly_credit") is not None:
                cost = self._buy(e, "c") + self._buy(e, "p") - self._sell(e, "lc") - self._sell(e, "lp") + 4 * COMM
                r["fly"] = (e["fly_credit"] - cost) / e["fly_risk"]
            if e.get("str_debit") is not None:
                r["str"] = (self._sell(e, "c") + self._sell(e, "p") - 2 * COMM - e["str_debit"]) / e["str_debit"]
            self.rows.append(r)
            for c in e["legs"].values():
                try:
                    self.remove_option_contract(c)
                except Exception:
                    pass
        self.open = still
        self.enter("ovn")

    def _cell(self, cond, key):
        xs = [(r["dec"], r[key]) for r in self.rows if r[key] is not None and cond(r)]
        if len(xs) < 3:
            return {"n": len(xs)}
        vals = [v for _, v in xs]; n = len(vals); m = sum(vals) / n
        cl = {}
        for d, v in xs:
            cl[d] = cl.get(d, 0.0) + (v - m)
        g = len(cl)
        se = math.sqrt(sum(u * u for u in cl.values()) * g / max(g - 1, 1)) / n if g > 1 else float("nan")
        exc = [v for d, v in xs if not (CRASH[0] <= d <= CRASH[1])]
        h1 = [v for d, v in xs if d <= H1_END]; h2 = [v for d, v in xs if d > H1_END]
        ri = [r["ri"] for r in self.rows if r[key] is not None and cond(r)]
        return {"n": n, "days": g, "mean": m, "med": statistics.median(vals), "t": m / se if se else float("nan"),
                "exc": sum(exc) / len(exc) if exc else float("nan"), "h1": sum(h1) / len(h1) if h1 else float("nan"),
                "h2": sum(h2) / len(h2) if h2 else float("nan"), "vals": vals, "ri": statistics.median(ri)}

    def on_end_of_algorithm(self):
        cells = {"ovn.cpi": lambda r: r["kind"] == "ovn" and r["label"] == "cpi",
                 "ovn.nfp": lambda r: r["kind"] == "ovn" and r["label"] == "nfp",
                 "ovn.pce": lambda r: r["kind"] == "ovn" and r["label"] == "pce",
                 "ovn.rel": lambda r: r["kind"] == "ovn" and r["label"] in ("cpi", "nfp", "pce"),
                 "ovn.ctl": lambda r: r["kind"] == "ovn" and r["label"] == "none",
                 "intra.fomc": lambda r: r["kind"] == "intra" and r["label"] == "fomc",
                 "intra.ctl": lambda r: r["kind"] == "intra" and r["label"] == "none"}
        for key in ("fly", "str"):
            res = {k: self._cell(f, key) for k, f in cells.items()}
            for k, c in res.items():
                if c.get("n", 0) < 3:
                    self.set_runtime_statistic(f"{key.upper()}.{k}", f"n={c.get('n', 0)}")
                    continue
                ctl = res["ovn.ctl" if k.startswith("ovn") else "intra.ctl"]
                tv = float("nan")
                if not k.endswith("ctl") and ctl.get("n", 0) >= 3:
                    se = math.sqrt(statistics.pvariance(c["vals"]) / c["n"] + statistics.pvariance(ctl["vals"]) / ctl["n"])
                    tv = (c["mean"] - ctl["mean"]) / se if se else float("nan")
                self.set_runtime_statistic(
                    f"{key.upper()}.{k}",
                    f"n={c['n']}/{c['days']}d mean={c['mean']*100:+.1f}% med={c['med']*100:+.1f}% t_day={c['t']:.2f} "
                    f"exc={c['exc']*100:+.1f}% h1={c['h1']*100:+.1f}% h2={c['h2']*100:+.1f}% t_vs_ctl={tv:.2f} "
                    f"real/impl_med={c['ri']:.2f}")
        self.set_runtime_statistic("skips", ",".join(f"{k}={v}" for k, v in sorted(self.skips.items())))
        self.set_runtime_statistic("rows", str(len(self.rows)))
