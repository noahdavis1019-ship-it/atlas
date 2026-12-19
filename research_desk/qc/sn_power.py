# QuantConnect (LEAN) POWER CHECK, no orders, no returns: how many discovery Thursdays qualify for
# the single-name 1DTE cells RS-P (pin fly) and RS-W (wall condor)? 0DTE pre-registration v2 / v2.1
# item 3 / item 7. Coordinator's rule (2026-12-19): run the return test only if a cell's pooled
# qualifying n >= 80; otherwise record "underpowered, not run" and close the 0DTE line.
# Names: AAPL MSFT NVDA TSLA AMZN META. Thursday 14:00, options expiring that Friday (1DTE).
#   Weeks with a scheduled 8-K 2.02 from Monday through Friday before 09:30 are skipped
#   (catalysts/earnings_202.csv, scheduled = 1; complete for these names, 4 a year). A Friday holiday
#   (no Friday expiry) is skipped.
#   OI: the 09:35 option-universe snapshot, contracts expiring that Friday. IM: Friday ATM straddle
#   mid at 14:00. RS-P: max-OI strike within 0.5 x IM of spot; IFLY wings 1% of spot (0.25% tol).
#   RS-W: call wall and put wall each 0.5-2.0 x IM from spot; IC wings 0.6% beyond (0.25% tol).
#   Tradeability (single names, v2): bid > 0, ask > 0, spread <= max($0.05, 10% of mid) on every leg.
# Window: discovery 2024-01-02..2025-06-30. Counts only, in runtime statistics.
# Research only: runs on QuantConnect, never on the Atlas account.
try:
    from AlgorithmImports import *
except ImportError:  # local tests import the pure functions below
    QCAlgorithm = object
    from datetime import date, datetime, timedelta

try:
    from market_levels import max_oi_strike, walls
    from odte_core import nearest
except ImportError:
    from research_desk.market_levels import max_oi_strike, walls
    from research_desk.odte_core import nearest

NAMES = ("AAPL", "MSFT", "NVDA", "TSLA", "AMZN", "META")
SKIP_WEEKS = "AAPL:20240201;AAPL:20240502;AAPL:20240801;AAPL:20241031;AAPL:20250130;AAPL:20250501;AMZN:20240201;AMZN:20240502;AMZN:20240801;AMZN:20241031;AMZN:20250206;AMZN:20250501;META:20240201;META:20240425;META:20240801;META:20241031;META:20250130;META:20250501;MSFT:20240201;MSFT:20240425;MSFT:20240801;MSFT:20241031;MSFT:20250130;MSFT:20250501;NVDA:20240222;NVDA:20240523;NVDA:20240829;NVDA:20241121;NVDA:20250227;NVDA:20250529;TSLA:20240125;TSLA:20240425;TSLA:20240725;TSLA:20241024;TSLA:20250130;TSLA:20250424"
WING_PCT, IC_WING_PCT, WING_TOL = 0.01, 0.006, 0.0025
PIN_MAX_IM = 0.5
BAND_LO, BAND_HI = 0.5, 2.0
SUB_PCT = 0.10
SPREAD_ABS, SPREAD_REL = 0.05, 0.10


# ---- verbatim from qc/odte_v2_spy.py (tests/test_sn_power.py fails if they drift) ----
def in_band(dist, im):
    return BAND_LO * im <= dist <= BAND_HI * im


def _wing(ks, target, spot):
    k = nearest(ks, target, spot)
    return k if abs(k - target) <= WING_TOL * spot else None


def fly_at(ks, spot, k0):
    if k0 not in ks:
        return None
    kc, kp = _wing(ks, k0 + WING_PCT * spot, spot), _wing(ks, k0 - WING_PCT * spot, spot)
    if kc is None or kp is None or not kc > k0 > kp:
        return None
    return [(-1, "C", k0), (-1, "P", k0), (1, "C", kc), (1, "P", kp)]


def pin_fly(ks, spot, k_pin, im):
    if k_pin is None or abs(k_pin - spot) > PIN_MAX_IM * im:
        return None
    return fly_at(ks, spot, k_pin)


def condor(ks, spot, kc, kp):
    if kc is None or kp is None or not kc > spot > kp or kc not in ks or kp not in ks:
        return None
    wc, wp = _wing(ks, kc + IC_WING_PCT * spot, spot), _wing(ks, kp - IC_WING_PCT * spot, spot)
    if wc is None or wp is None or not wc > kc or not wp < kp:
        return None
    return [(-1, "C", kc), (-1, "P", kp), (1, "C", wc), (1, "P", wp)]


def wall_condor(ks, spot, im, wl):
    cw, pw = wl
    if cw is None or pw is None or not (in_band(cw - spot, im) and in_band(spot - pw, im)):
        return None
    return condor(ks, spot, cw, pw)
# ---- end verbatim ----


def leg_ok(bid, ask):
    return bid > 0 and ask > 0 and (ask - bid) <= max(SPREAD_ABS, SPREAD_REL * (bid + ask) / 2)


def skip_weeks(s):
    out = {}
    for tok in s.split(";"):
        if tok:
            sym, d = tok.split(":")
            out.setdefault(sym, set()).add(date(int(d[:4]), int(d[4:6]), int(d[6:8])))
    return out


class SnPower(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2024, 1, 2)
        self.set_end_date(2025, 6, 30)
        self.set_cash(1_000_000)
        self.skip = skip_weeks(SKIP_WEEKS)
        self.eq = {n: self.add_equity(n, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
                   for n in NAMES}
        self.cnt = {n: {} for n in NAMES}
        self.oi, self.subs = {}, {}
        thu = self.date_rules.every(DayOfWeek.THURSDAY)
        self.schedule.on(thu, self.time_rules.at(9, 35), self.snapshot)
        self.schedule.on(thu, self.time_rules.at(13, 40), self.prep)
        self.schedule.on(thu, self.time_rules.at(14, 0), self.check)
        self.schedule.on(thu, self.time_rules.at(15, 55), self.clear)

    def _c(self, n, k):
        self.cnt[n][k] = self.cnt[n].get(k, 0) + 1

    def _fri(self):
        return self.time.date() + timedelta(days=1)

    def snapshot(self):
        fri = self._fri()
        self.oi = {}
        for n, sym in self.eq.items():
            try:
                rows = [c for c in self.option_chain(sym) if c.expiry.date() == fri]
            except Exception:
                rows = []
            self.oi[n] = [{"right": "C" if c.right == OptionRight.CALL else "P", "strike": float(c.strike),
                           "oi": float(getattr(c, "open_interest", 0) or 0)} for c in rows]

    def prep(self):
        fri = self._fri()
        self.subs = {n: {} for n in NAMES}
        for n, sym in self.eq.items():
            spot = self.securities[sym].price
            if not spot:
                continue
            for c in self.option_chain_provider.get_option_contract_list(sym, self.time):
                if c.id.date.date() != fri or abs(c.id.strike_price / spot - 1) > SUB_PCT:
                    continue
                self.add_option_contract(c, Resolution.MINUTE)
                self.subs[n][("C" if c.id.option_right == OptionRight.CALL else "P", float(c.id.strike_price))] = c

    def _q(self, n, key):
        c = self.subs.get(n, {}).get(key)
        if c is None or not self.securities.contains_key(c):
            return None
        s = self.securities[c]
        return s.bid_price, s.ask_price

    def _tradeable(self, n, legs):
        qs = [self._q(n, (r, k)) for _, r, k in legs]
        return all(q is not None and leg_ok(*q) for q in qs)

    def check(self):
        today = self.time.date()
        for n, sym in self.eq.items():
            self._c(n, "thursdays")
            if today in self.skip.get(n, set()):
                self._c(n, "earnings_week")
                continue
            subs = self.subs.get(n, {})
            if not subs:
                self._c(n, "no_friday_expiry")
                continue
            spot = self.securities[sym].price
            ks = sorted({k for r, k in subs if r == "C"} & {k for r, k in subs if r == "P"})
            if not spot or not ks:
                self._c(n, "no_chain")
                continue
            k0 = nearest(ks, spot, spot)
            qc, qp = self._q(n, ("C", k0)), self._q(n, ("P", k0))
            if not qc or not qp or min(qc + qp) <= 0:
                self._c(n, "atm_quote")
                continue
            self._c(n, "measured")
            im = (qc[0] + qc[1]) / 2 + (qp[0] + qp[1]) / 2
            oi = self.oi.get(n, [])
            kp = max_oi_strike(oi, spot) if oi else None
            if kp is not None and abs(kp - spot) <= PIN_MAX_IM * im:
                self._c(n, "P_near")
                legs = pin_fly(ks, spot, kp, im)
                if legs is not None:
                    self._c(n, "P_strikes")
                    if self._tradeable(n, legs):
                        self._c(n, "P_qualify")
            wl = walls(oi, spot) if oi else (None, None)
            if wl[0] is not None and wl[1] is not None and in_band(wl[0] - spot, im) and in_band(spot - wl[1], im):
                self._c(n, "W_band")
                legs = wall_condor(ks, spot, im, wl)
                if legs is not None:
                    self._c(n, "W_strikes")
                    if self._tradeable(n, legs):
                        self._c(n, "W_qualify")

    def clear(self):
        for d in self.subs.values():
            for c in d.values():
                try:
                    self.remove_option_contract(c)
                except Exception:
                    pass
        self.subs = {}

    def on_end_of_algorithm(self):
        keys = ("thursdays", "earnings_week", "no_friday_expiry", "no_chain", "atm_quote", "measured",
                "P_near", "P_strikes", "P_qualify", "W_band", "W_strikes", "W_qualify")
        tot = {k: 0 for k in keys}
        for n in NAMES:
            c = self.cnt[n]
            for k in keys:
                tot[k] += c.get(k, 0)
            self.set_runtime_statistic(n, " ".join(f"{k}={c.get(k, 0)}" for k in keys)[:199])
        self.set_runtime_statistic("POOLED", " ".join(f"{k}={v}" for k, v in tot.items())[:199])
        self.set_runtime_statistic("VERDICT_INPUT", f"RS-P pooled n={tot['P_qualify']} RS-W pooled n={tot['W_qualify']} (run the return test only if >= 80)")
