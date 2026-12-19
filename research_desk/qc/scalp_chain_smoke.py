# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: intraday desk, options-bias scalp screen,
# chain-state candidates C2-C7 and C8 (reports/scalp_options_bias_prereg_2026-12-19.md, approved
# with edits 2026-12-19). Definitions are the shared ones in research_desk/market_levels.py
# (event desk + intraday desk, 2026-12-19), imported, never redefined here:
#   snapshot  = QC's daily option universe (self.option_chain) at 09:31: open interest and
#               implied_volatility as of the prior close, spot = underlying_last_price (the prior
#               close), t = (expiry - prior trading date) / 365; then market_levels' 7-day, +/-5%
#               universe. Matches QC's own gamma within ~0.5% (event desk, gex_smoke2 run
#               50534116062). Data-quality flag (head of desk, 0DTE pre-registration item 6):
#               gflag = 1 when the median |bs_gamma / QC greeks.gamma - 1| over the 20 near-ATM
#               contracts within 7 days exceeds 2%; flagged sessions are left out of C2-C5.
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
from datetime import timedelta
from market_levels import (implied_vol, bs_delta, gamma_quality, GAMMA_FLAG, net_gex, gex_universe, gamma_flip, max_oi_strike,
                           walls)

START, END = (2024, 1, 2), (2024, 2, 29)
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
            # live chain only for C6 (12:00 ATM straddle) and C7 (25-delta skew), nearest expiries
            o.set_filter(lambda u: u.include_weeklys().strikes(-30, 30).expiration(0, 3))
            self.eq[t] = e.symbol
            self.canon[o.symbol] = t
        self.vix = {}
        for name in ("VIX", "VIX9D"):
            try:
                self.vix[name] = self.add_data(CBOE, name, Resolution.DAILY).symbol
            except Exception as ex:
                self.debug(f"no {name}: {ex}")
        self.vlast = {}
        self.day = None
        self.prev_day = None
        self.last_session = None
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
            # the prior TRADING session: CBOE daily data also arrives on weekends, so a calendar
            # day with slices is not necessarily a session (smoke run 50538330594)
            self.prev_day = self.last_session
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
                self._morning(t)
        for kv in slice.option_chains:
            t = self.canon.get(kv.key)
            if t is None:
                continue
            ch = kv.value
            spot = float(self.securities[self.eq[t]].price)
            if not spot:
                continue
            if ks in SKEW_KS:
                self.r[t][f"sk{ks}"] = self._skew(ch, spot, d)
            if ks == 150:
                self.r[t]["im150"] = self._straddle(ch, spot, d)

    def _morning(self, t):
        """09:31: QC's option universe (OI, IV as of the prior close) -> regime, flip, max-OI."""
        today = self.time.date()
        if self.prev_day is None:
            return self._c("no_prior_session")
        try:
            rows = list(self.option_chain(self.eq[t]))
        except Exception as ex:
            return self._c(f"option_chain_error_{type(ex).__name__}")
        spot = next((float(c.underlying_last_price) for c in rows
                     if getattr(c, "underlying_last_price", 0)), 0.0)
        if not spot:
            return self._c("no_underlying_last_price")
        chain = []
        for c in rows:
            iv, oi = getattr(c, "implied_volatility", None), getattr(c, "open_interest", None)
            days = (c.expiry.date() - today).days
            if not iv or days < 0:
                continue
            chain.append({"right": "C" if c.right == OptionRight.CALL else "P", "strike": float(c.strike),
                          "t": (c.expiry.date() - self.prev_day).days / 365.0, "iv": float(iv),
                          "oi": float(oi or 0), "days": days})
        # data-quality check (shared market_levels.gamma_quality): our gamma vs QC's published gamma
        # on the 20 near-ATM contracts within 7 days
        qrows = [{"strike": float(c.strike), "t": (c.expiry.date() - self.prev_day).days / 365.0,
                  "iv": float(getattr(c, "implied_volatility", 0) or 0),
                  "qc_gamma": float(c.greeks.gamma or 0) if getattr(c, "greeks", None) is not None else 0.0}
                 for c in rows if 0 <= (c.expiry.date() - today).days <= 7]
        gq = gamma_quality(qrows, spot)
        R0 = self.r[t]
        R0["gerr"] = gq if gq is not None else NAN
        R0["gflag"] = 1 if gq is None or gq > GAMMA_FLAG else 0
        if R0["gflag"]:
            self._c("gex_flagged")
        uni = gex_universe(chain, spot)
        if not uni:
            return self._c("empty_universe")
        R = self.r[t]
        R["pc"] = spot
        R["gex"] = net_gex(uni, spot)
        fl = gamma_flip(uni, spot)
        R["flip"] = fl if fl is not None else NAN
        z = [e for e in chain if e["days"] == 0]
        R["n0"] = len(z)
        if z:
            mx = max_oi_strike(z, spot)
            cw, pw = walls(z, spot)
            R["mx"] = mx if mx is not None else NAN
            R["cw"] = cw if cw is not None else NAN
            R["pw"] = pw if pw is not None else NAN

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
        if all(self.a[t]["o"][0] != self.a[t]["o"][0] for t in UNDS):
            self._reset()  # no regular-session bars: a weekend / holiday slice, not a session
            return
        self.last_session = d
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
                   "vix": R.get("vix", NAN), "vix9": R.get("vix9", NAN),
                   "gflag": R.get("gflag", 1), "gerr": R.get("gerr", NAN), "hi12": hi12, "lo12": lo12,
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
