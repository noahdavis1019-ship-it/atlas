# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: intraday desk, options-bias scalp screen,
# chain-state candidates C2-C7 and C8 (reports/scalp_options_bias_prereg_2026-12-19.md, approved
# with edits 2026-12-19). Definitions are the shared ones in research_desk/market_levels.py
# (event desk + intraday desk, 2026-12-19), imported, never redefined here:
#   snapshot  = SPY/QQQ options expiring within 7 days, strikes within +/-5% of spot; IV solved
#               (market_levels.implied_vol, BS, rate 0) from each contract's mid at the PRIOR
#               session's 15:59 bar; OI = the figure QC holds at 09:31 (the prior day's end of day)
#   GEX sign  = calls +, puts - (customers long, dealers short: the usual, unobserved assumption)
#   C2/C5 regime, C3 flip: at the prior close price; C4 max-OI strike: that day's expiry only
# C6 implied vs realized: at 12:00, 0DTE (else nearest) ATM straddle mid / spot vs the 09:30-12:00
#   high-low range / open. C7 skew: nearest expiry, IV(25-delta put) - IV(25-delta call) from live
#   mids at 09:45, 10:30, 13:00. C8: CBOE VIX9D / VIX at the prior close.
# Rows stay in memory (QC keeps 100 KB of log per backtest and per day); the pre-registered
# analysis research_desk/scalp_chain_stats.py (uploaded beside this file by run_qc) runs at the
# end; its verdict lines go to runtime statistics and the log, the rows to the ObjectStore. Prices are raw underlying minute bars; a bar's
# index k = minutes after 09:30 of its START; o_k = open of bar k (the entry after a signal at k).
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
from datetime import datetime, time as dtime
import math
import pandas as pd
from scalp_chain_stats import analyze
from market_levels import (implied_vol, bs_delta, net_gex, gamma_flip, max_oi_strike, walls,
                           GEX_MAX_DAYS, GEX_BAND)

START, END = (2024, 1, 2), (2025, 6, 30)
UNDS = ("SPY", "QQQ")
N = 390
NAN = float("nan")
COSTS = {"SPY": 0.9, "QQQ": 0.5}  # config.MICRO_COST_BPS (MES / MNQ round trip); a test pins it
DECS = (30, 60, 90, 270, 330)            # 10:00 10:30 11:00 14:00 15:00
PRICE_KS = sorted({0, 29, 59, 60, 90, 120, 149, 150, 209, 210, 270, 299, 329, 330} |
                  {k - 1 for k in DECS} | {k - 31 for k in DECS if k >= 31} | set(DECS) |
                  {k + 30 for k in DECS} | {k + 60 for k in DECS if k + 60 < N})
SKEW_KS = (15, 60, 210)                  # 09:45, 10:30, 13:00 (slice time = end of bar k-1)


def _f(x, nd=4):
    return "nan" if x is None or x != x else f"{x:.{nd}f}"


class ScalpChain(QCAlgorithm):
    def initialize(self):
        self.set_start_date(*START)
        self.set_end_date(*END)
        self.set_cash(100_000)
        self.eq, self.canon = {}, {}
        for t in UNDS:
            e = self.add_equity(t, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW)
            o = self.add_option(t, Resolution.MINUTE)
            o.set_filter(lambda u: u.include_weeklys().strikes(-40, 40).expiration(0, GEX_MAX_DAYS))
            self.eq[t] = e.symbol
            self.canon[o.symbol] = t
        self.vix = {}
        for name in ("VIX", "VIX9D"):
            try:
                self.vix[name] = self.add_data(CBOE, name, Resolution.DAILY).symbol
            except Exception as ex:
                self.debug(f"no {name}: {ex}")
        self.vlast = {}
        self.prev_snap = {t: None for t in UNDS}   # (date, spot, {symbol: dict}) from 15:59
        self.day = None
        self.rows = []
        self.cnt = {}
        self._reset()

    def _c(self, k):
        self.cnt[k] = self.cnt.get(k, 0) + 1

    def _reset(self):
        self.a = {t: {"o": [NAN] * N, "c": [NAN] * N, "h": [NAN] * N, "l": [NAN] * N} for t in UNDS}
        self.r = {t: {} for t in UNDS}

    @staticmethod
    def _k(t):
        return t.hour * 60 + t.minute - 570

    def _years(self, expiry):
        end = datetime(expiry.year, expiry.month, expiry.day, 16, 0)
        return max((end - self.time).total_seconds(), 60.0) / (365.0 * 86400.0)

    def _mid(self, c):
        b, a = float(c.bid_price), float(c.ask_price)
        return (a + b) / 2 if a > 0 and b > 0 and a >= b else None

    def on_data(self, slice):
        d = self.time.date()
        if self.day is not None and d != self.day:
            self._flush()
        self.day = d
        for name, sym in self.vix.items():
            if slice.contains_key(sym):
                self.vlast[name] = float(slice[sym].value)
        for t, sym in self.eq.items():
            if slice.bars.contains_key(sym):
                b = slice.bars[sym]
                k = self._k(b.time)
                if 0 <= k < N:
                    A = self.a[t]
                    A["o"][k], A["c"][k], A["h"][k], A["l"][k] = float(b.open), float(b.close), float(b.high), float(b.low)
        ks = self._k(self.time)  # slice time = end of the bar that started at ks - 1
        if ks == 1:  # VIX / VIX9D as known at the open: the prior session's close
            for t in UNDS:
                self.r[t]["vix"], self.r[t]["vix9"] = self.vlast.get("VIX", NAN), self.vlast.get("VIX9D", NAN)
        for kv in slice.option_chains:
            t = self.canon.get(kv.key)
            if t is None:
                continue
            ch = kv.value
            spot = float(self.securities[self.eq[t]].price)
            if not spot:
                continue
            if ks == 1:
                self._morning(t, ch, spot)
            if ks in SKEW_KS:
                self.r[t][f"sk{ks}"] = self._skew(ch, spot, d)
            if ks == 150:
                self.r[t]["im150"] = self._straddle(ch, spot, d)
            if ks == 389:
                self._evening(t, ch, spot, d)

    def _morning(self, t, ch, spot):
        """09:31: join the prior close's IV snapshot to today's OI; regime, flip, walls."""
        ps = self.prev_snap[t]
        if ps is None:
            return self._c("no_prev_snapshot")
        pdate, pspot, snap = ps
        today = self.time.date()
        chain = []
        for c in ch:
            s = c.symbol
            if s not in snap:
                continue
            oi = float(c.open_interest or 0)
            e = dict(snap[s])
            e["oi"] = oi
            e["days"] = (s.id.date.date() - today).days
            if e["days"] < 0:
                continue
            chain.append(e)
        if not chain:
            return self._c("empty_join")
        R = self.r[t]
        R["pc"] = pspot
        R["gex"] = net_gex(chain, pspot)
        fl = gamma_flip(chain, pspot)
        R["flip"] = fl if fl is not None else NAN
        z = [e for e in chain if e["days"] == 0]
        R["n0"] = len(z)
        if z:
            mx = max_oi_strike(z, pspot)
            cw, pw = walls(z, pspot)
            R["mx"], R["cw"], R["pw"] = (mx if mx is not None else NAN), (cw if cw is not None else NAN), (pw if pw is not None else NAN)
        R["oi_tot"] = sum(e["oi"] for e in chain)

    def _evening(self, t, ch, spot, d):
        """15:59: IVs from mids for tomorrow's snapshot (expiry within 7 days, +/-5%)."""
        snap = {}
        for c in ch:
            s = c.symbol
            days = (s.id.date.date() - d).days
            k = float(s.id.strike_price)
            if days > GEX_MAX_DAYS or abs(k / spot - 1) > GEX_BAND or s.id.date.date() <= d:
                continue  # expires today or later than 7 days: not in tomorrow's universe
            m = self._mid(c)
            if m is None:
                continue
            right = "C" if s.id.option_right == OptionRight.CALL else "P"
            yrs = self._years(s.id.date)
            iv = implied_vol(m, right, spot, k, yrs)
            if iv is None:
                continue
            snap[s] = {"right": right, "strike": k, "t": yrs, "iv": iv}
        self.prev_snap[t] = (d, spot, snap) if snap else None
        if not snap:
            self._c("empty_evening_snapshot")

    def _front(self, ch, d):
        exps = sorted({c.symbol.id.date.date() for c in ch if c.symbol.id.date.date() >= d})
        return exps[0] if exps else None

    def _straddle(self, ch, spot, d):
        ex = self._front(ch, d)
        if ex is None:
            return NAN
        cs = [c for c in ch if c.symbol.id.date.date() == ex]
        if not cs:
            return NAN
        k = min({float(c.symbol.id.strike_price) for c in cs}, key=lambda x: abs(x - spot))
        legs = [c for c in cs if float(c.symbol.id.strike_price) == k]
        mids = [self._mid(c) for c in legs]
        if len(legs) != 2 or any(m is None for m in mids):
            return NAN
        return sum(mids) / spot

    def _skew(self, ch, spot, d):
        ex = self._front(ch, d)
        if ex is None:
            return NAN
        best = {"C": None, "P": None}
        for c in ch:
            s = c.symbol
            if s.id.date.date() != ex:
                continue
            m = self._mid(c)
            if m is None:
                continue
            right = "C" if s.id.option_right == OptionRight.CALL else "P"
            k = float(s.id.strike_price)
            yrs = self._years(s.id.date)
            iv = implied_vol(m, right, spot, k, yrs)
            if iv is None:
                continue
            dl = bs_delta(right, spot, k, yrs, iv)
            gap = abs(abs(dl) - 0.25)
            if best[right] is None or gap < best[right][0]:
                best[right] = (gap, iv)
        if best["C"] is None or best["P"] is None:
            return NAN
        return best["P"][1] - best["C"][1]

    def _flush(self):
        d = self.day
        for t in UNDS:
            A, R = self.a[t], self.r[t]
            o, c = A["o"], A["c"]
            if o[0] != o[0]:
                self._c("no_open")
                continue
            last = next((x for x in reversed(c) if x == x), NAN)
            hi12 = max((x for x in A["h"][:150] if x == x), default=NAN)
            lo12 = min((x for x in A["l"][:150] if x == x), default=NAN)
            dh = max((x for x in A["h"] if x == x), default=NAN)
            dl = min((x for x in A["l"] if x == x), default=NAN)
            row = {"date": pd.Timestamp(d), "sym": t, "pc": R.get("pc", NAN), "gex": R.get("gex", NAN),
                   "flip": R.get("flip", NAN), "mx": R.get("mx", NAN), "cw": R.get("cw", NAN),
                   "pw": R.get("pw", NAN), "n0": R.get("n0", 0), "im150": R.get("im150", NAN),
                   "sk15": R.get("sk15", NAN), "sk60": R.get("sk60", NAN), "sk210": R.get("sk210", NAN),
                   "vix": R.get("vix", NAN), "vix9": R.get("vix9", NAN), "hi12": hi12, "lo12": lo12,
                   "dh": dh, "dl": dl, "last": last}
            for k in PRICE_KS:
                row[f"o{k}"], row[f"c{k}"] = o[k], c[k]
            self.rows.append(row)
        self._reset()

    def on_end_of_algorithm(self):
        if self.day is not None:
            self._flush()
        self.set_runtime_statistic("rows", str(len(self.rows)))
        if self.rows:
            df = pd.DataFrame(self.rows)
            try:
                self.object_store.save("atlas-desk/scalp_chain_rows.csv", df.to_csv(index=False))
            except Exception as ex:
                self.set_runtime_statistic("object_store", f"failed: {ex}"[:190])
            for i, line in enumerate(analyze(df, COSTS)):
                self.log(line)
                self.set_runtime_statistic(f"L{i:02d}", line[:190])
        self.set_runtime_statistic("counts", ",".join(f"{k}={v}" for k, v in sorted(self.cnt.items())) or "none")
