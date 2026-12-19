# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: intraday desk, options-bias scalp screen,
# profile / auction candidates C10 and C11 (reports/scalp_options_bias_prereg_2026-12-19.md,
# approved with edits 2026-12-19). Shared definition: market_levels.value_area (0.05%-of-prior-
# close bins, each bar's volume at its typical price, POC = largest bin, 70% value area).
# Anchors: 'prior' = prior session (PRIMARY), 's5' = the last 5 sessions, 'swing' = from the most
# recent daily pivot confirmed by a 1-ATR reversal (zigzag on daily highs / lows, ATR = mean of the
# prior 14 sessions' high-low range), at most 60 sessions back.
# C10 setup: first bar from 10:00 to 15:00 whose low touches VAL from above (prior bar closed above)
#   -> long; whose high touches VAH from below -> short. Entry = next bar's open; target = POC;
#   stop = 0.25 ATR beyond the level; a bar that reaches both counts as the stop; a gap through the
#   stop fills at the bar's open; otherwise out at the last close. Setups whose entry is already
#   past the POC are skipped (counted). ctl = the same side from the 10:00 open to the close.
# C11: open outside the prior session's value; minutes of 09:30-10:30 closing back inside value.
# Bias (C10b-d): the prior session's put/call volume ratio, computed here exactly as qc/scalp_flow.py
# does (options expiring within 7 days, +-20 listed strikes, minute trade-bar volume summed by right).
# Reading the flow run's ObjectStore rows returned nothing (smoke 50539557559: run_qc makes a new
# QC project per run, and the stored rows were not visible to it).
# Analysis: research_desk/scalp_profile_stats.py (uploaded by run_qc) runs at the end; verdicts go
# to runtime statistics and the log, rows to the ObjectStore. Prices are raw minute bars; bar k =
# minutes after 09:30 of the bar's START.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import math
import pandas as pd
from market_levels import value_area
from scalp_profile_stats import analyze

START, END = (2024, 1, 2), (2025, 6, 30)
UNDS = ("SPY", "QQQ")
N = 390
NAN = float("nan")
COSTS = {"SPY": 0.9, "QQQ": 0.5}  # config.MICRO_COST_BPS (MES / MNQ round trip); a test pins it
ATR_DAYS = 14
STOP_ATR = 0.25     # stop distance beyond the touched level, in daily ATR
SWING_ATR = 1.0     # a daily reversal of 1 ATR confirms a pivot
SWING_MAX = 60      # sessions; a swing profile older than this is cut to the last 60
ENTRY_FIRST, ENTRY_LAST = 30, 330  # signal bars from 10:00 to 15:00
STRIKES, MAX_DTE = 20, 7  # same chain as qc/scalp_flow.py's P/C


class ScalpProfile(QCAlgorithm):
    def initialize(self):
        self.set_start_date(*START)
        self.set_end_date(*END)
        self.set_cash(100_000)
        self.eq = {t: self.add_equity(t, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW).symbol
                   for t in UNDS}
        self.hist = {t: [] for t in UNDS}   # past sessions: dict(d, o, h, l, c, v lists)
        self.canon = {}
        for t in UNDS:
            o = self.add_option(t, Resolution.MINUTE)
            o.set_filter(lambda u: u.include_weeklys().strikes(-STRIKES, STRIKES).expiration(0, MAX_DTE))
            self.canon[o.symbol] = t
        self.day = None
        self.trades, self.days = [], []
        self.cnt = {}
        self._reset()

    def _c(self, k):
        self.cnt[k] = self.cnt.get(k, 0) + 1

    def _reset(self):
        self.a = {t: {x: [NAN] * N for x in ("o", "h", "l", "c")} | {"v": [0.0] * N} for t in UNDS}
        self.cv = {t: 0.0 for t in UNDS}
        self.pv = {t: 0.0 for t in UNDS}

    def on_data(self, slice):
        d = self.time.date()
        if self.day is not None and d != self.day:
            self._flush()
        self.day = d
        for t, sym in self.eq.items():
            if slice.bars.contains_key(sym):
                b = slice.bars[sym]
                k = b.time.hour * 60 + b.time.minute - 570
                if 0 <= k < N:
                    A = self.a[t]
                    A["o"][k], A["h"][k], A["l"][k], A["c"][k] = float(b.open), float(b.high), float(b.low), float(b.close)
                    A["v"][k] = float(b.volume)
        for kv in slice.option_chains:
            t = self.canon.get(kv.key)
            if t is None:
                continue
            for sym, tb in kv.value.trade_bars.items():
                k = tb.time.hour * 60 + tb.time.minute - 570
                if 0 <= k < N and tb.volume > 0:
                    if sym.id.option_right == OptionRight.CALL:
                        self.cv[t] += float(tb.volume)
                    else:
                        self.pv[t] += float(tb.volume)

    # ------------------------------------------------------------------ anchors
    @staticmethod
    def _bars(sessions):
        out = []
        for s in sessions:
            out += [(h, l, c, v) for h, l, c, v in zip(s["h"], s["l"], s["c"], s["v"]) if c == c and v > 0]
        return out

    @staticmethod
    def _daily(s):
        hs = [x for x in s["h"] if x == x]
        ls = [x for x in s["l"] if x == x]
        cs = [x for x in s["c"] if x == x]
        return (max(hs), min(ls), cs[-1]) if hs and ls and cs else None

    def _swing_start(self, H, atr):
        """Index of the last daily pivot confirmed by a reversal of SWING_ATR x atr (zigzag)."""
        dl = [self._daily(s) for s in H]
        trend, hi, hi_i, lo, lo_i, last = 0, -1e18, 0, 1e18, 0, None
        for i, x in enumerate(dl):
            if x is None:
                continue
            h, l, _ = x
            if h > hi:
                hi, hi_i = h, i
            if l < lo:
                lo, lo_i = l, i
            if trend >= 0 and l <= hi - SWING_ATR * atr:      # swing high confirmed
                last, trend, lo, lo_i = hi_i, -1, l, i
                hi, hi_i = h, i
            elif trend <= 0 and h >= lo + SWING_ATR * atr:    # swing low confirmed
                last, trend, hi, hi_i = lo_i, 1, h, i
                lo, lo_i = l, i
        return last

    # ------------------------------------------------------------------ simulation
    def _sim(self, A, side, level, poc, stop_dist):
        o, h, l, c = A["o"], A["h"], A["l"], A["c"]
        last = next((x for x in reversed(c) if x == x), NAN)
        for k in range(ENTRY_FIRST, ENTRY_LAST):
            if c[k - 1] != c[k - 1] or l[k] != l[k] or k + 1 >= N or o[k + 1] != o[k + 1]:
                continue
            touch = (l[k] <= level < c[k - 1]) if side > 0 else (h[k] >= level > c[k - 1])
            if not touch:
                continue
            e = o[k + 1]
            if (side > 0 and e >= poc) or (side < 0 and e <= poc):
                self._c("entry_past_poc")
                return None
            stop = level - stop_dist if side > 0 else level + stop_dist
            x = None
            for j in range(k + 1, N):
                if h[j] != h[j]:
                    continue
                if side > 0:
                    if l[j] <= stop:
                        x = min(o[j], stop) if o[j] == o[j] else stop
                        break
                    if h[j] >= poc:
                        x = poc
                        break
                else:
                    if h[j] >= stop:
                        x = max(o[j], stop) if o[j] == o[j] else stop
                        break
                    if l[j] <= poc:
                        x = poc
                        break
            if x is None:
                x = last
            ctl = side * (last / o[30] - 1) * 1e4 if o[30] == o[30] else NAN
            return side * (x / e - 1) * 1e4, ctl
        return None

    def _flush(self):
        d = self.day
        for t in UNDS:
            A = self.a[t]
            o, c = A["o"], A["c"]
            if o[0] != o[0]:
                continue
            H = self.hist[t]
            last = next((x for x in reversed(c) if x == x), NAN)
            if len(H) >= ATR_DAYS + 1:
                dd = [self._daily(s) for s in H[-ATR_DAYS:]]
                pc = self._daily(H[-1])[2]
                atr_p = sum(x[0] - x[1] for x in dd if x) / max(1, sum(1 for x in dd if x))
                anchors = {"prior": H[-1:], "s5": H[-5:]}
                si = self._swing_start(H[-SWING_MAX:], atr_p)
                if si is not None:
                    anchors["swing"] = H[-SWING_MAX:][si:]
                else:
                    self._c("no_swing")
                va_prior = None
                for name, sess in anchors.items():
                    va = value_area(self._bars(sess), pc)
                    if va is None:
                        continue
                    if name == "prior":
                        va_prior = va
                    for setup, side, lvl in (("val", 1, va["val"]), ("vah", -1, va["vah"])):
                        r = self._sim(A, side, lvl, va["poc"], STOP_ATR * atr_p)
                        if r is not None:
                            self.trades.append({"date": pd.Timestamp(d), "sym": t, "anchor": name,
                                                "setup": setup, "ret": r[0], "ctl": r[1]})
                if va_prior is not None:
                    side = 1 if o[0] > va_prior["vah"] else (-1 if o[0] < va_prior["val"] else 0)
                    inside = sum(1 for k in range(60) if c[k] == c[k] and va_prior["val"] <= c[k] <= va_prior["vah"])
                    self.days.append({"date": pd.Timestamp(d), "sym": t, "oc": (last / o[0] - 1) * 1e4,
                                      "pcd": self.pv[t] / self.cv[t] if self.cv[t] > 0 else NAN, "open_side": side, "inside60": inside,
                                      "r60c": (last / o[60] - 1) * 1e4 if o[60] == o[60] else NAN})
            else:
                self._c("warmup")
            H.append({"d": d, **{x: list(A[x]) for x in ("o", "h", "l", "c", "v")}})
            del H[:-SWING_MAX - 1]
        self._reset()

    def on_end_of_algorithm(self):
        if self.day is not None:
            self._flush()
        self.set_runtime_statistic("trades", str(len(self.trades)))
        self.set_runtime_statistic("days", str(len(self.days)))
        self.set_runtime_statistic("counts", ",".join(f"{k}={v}" for k, v in sorted(self.cnt.items())) or "none")
        if self.days:
            tr, dy = pd.DataFrame(self.trades), pd.DataFrame(self.days)
            try:
                self.object_store.save("atlas-desk/scalp_profile_trades.csv", tr.to_csv(index=False))
                self.object_store.save("atlas-desk/scalp_profile_days.csv", dy.to_csv(index=False))
            except Exception as ex:
                self.set_runtime_statistic("object_store", f"failed: {ex}"[:190])
            for i, line in enumerate(analyze(tr, dy, COSTS)):
                self.log(line)
                self.set_runtime_statistic(f"L{i:02d}", line[:190])
