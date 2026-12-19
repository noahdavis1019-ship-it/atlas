# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: intraday desk, options-bias scalp screen,
# flow candidates C1 / C9 / C13 / C14 (reports/scalp_options_bias_prereg_2026-12-19.md, approved
# by head of desk 2026-12-19 with edits). Logs one row per underlying per session; all deciles,
# power checks, gates and controls are computed locally from those rows
# (research_desk/scalp_flow_stats.py, the same code locally and in QC).
#
# Universe: SPY and QQQ options, expiries 0-7 days, strikes +-20 listed strikes around spot,
# minute trade and quote bars. Short-dated near strikes carry most of the day's option volume;
# the whole chain would multiply the data QC must stream.
# C1 "minute-bar aggression" (NOT customer flow: minute data cannot sign single trades): for each
#   0DTE contract minute, sign = +1 if the trade bar's close is above that minute's quote mid, -1 if
#   below, 0 at the mid; agg += sign x volume x delta; adv += |volume x delta|. Delta from QC's
#   Black-Scholes price model (IV implied from the contract price), fixed for every candidate.
# C9 put/call volume: put volume / call volume over the filtered chain, 09:30-10:30 and whole day.
# C13 0DTE share: 0DTE volume / filtered-chain volume, 09:30-11:00.
# C14 uses C9's 10:30 P/C for both underlyings.
# Prices: underlying minute bars, raw. Bar k = minutes after 09:30 of the bar's START; a signal
# at decision k uses bars k' < k (closed by T); entry = open of bar k (the next bar after the
# signal); exits = open of bar k+30 / k+60, or the last regular bar's close (eod).
# QC keeps only 100 KB of log per backtest and per day (2026-12-19), so the rows stay in memory
# and the pre-registered analysis (research_desk/scalp_flow_stats.py, uploaded beside this file
# by run_qc) runs here at the end; its ~20 verdict lines go to runtime statistics (and the log),
# and the rows to the ObjectStore.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import math
import pandas as pd
from scalp_flow_stats import analyze

START, END = (2024, 1, 2), (2024, 1, 31)
UNDS = ("SPY", "QQQ")
DECS = (30, 60, 90, 270, 330)   # 10:00, 10:30, 11:00, 14:00, 15:00: the scalp table's decision grid
STRIKES, MAX_DTE = 20, 7
N = 390
NAN = float("nan")
COSTS = {"SPY": 0.9, "QQQ": 0.5}  # config.MICRO_COST_BPS (MES / MNQ round trip); a test pins it


def _f(x, nd=4):
    return "nan" if x is None or x != x else f"{x:.{nd}f}"


class ScalpFlow(QCAlgorithm):
    def initialize(self):
        self.set_start_date(*START)
        self.set_end_date(*END)
        self.set_cash(100_000)
        self.eq, self.canon = {}, {}
        for t in UNDS:
            e = self.add_equity(t, Resolution.MINUTE, data_normalization_mode=DataNormalizationMode.RAW)
            o = self.add_option(t, Resolution.MINUTE)
            o.set_filter(lambda u: u.include_weeklys().strikes(-STRIKES, STRIKES).expiration(0, MAX_DTE))
            o.price_model = OptionPriceModels.black_scholes()
            self.eq[t] = e.symbol
            self.canon[o.symbol] = t
        self.day = None
        self.rows = []
        self.skips = {}
        self.greek_fail = 0
        self._reset()

    def _reset(self):
        z = lambda: [NAN] * N
        zero = lambda: [0.0] * N
        self.a = {t: {"o": z(), "c": z(), "cv": zero(), "pv": zero(), "v0": zero(), "agg": zero(),
                      "adv": zero()} for t in UNDS}

    def _k(self, t):
        return t.hour * 60 + t.minute - 570

    def on_data(self, slice):
        d = self.time.date()
        if self.day is not None and d != self.day:
            self._flush()
        self.day = d
        for t, sym in self.eq.items():
            if slice.bars.contains_key(sym):
                b = slice.bars[sym]
                k = self._k(b.time)
                if 0 <= k < N:
                    self.a[t]["o"][k], self.a[t]["c"][k] = float(b.open), float(b.close)
        for kv in slice.option_chains:
            t = self.canon.get(kv.key)
            if t is None:
                continue
            ch, A = kv.value, self.a[t]
            for s, tb in ch.trade_bars.items():
                k = self._k(tb.time)
                if not 0 <= k < N:
                    continue
                v = float(tb.volume)
                if v <= 0:
                    continue
                call = s.id.option_right == OptionRight.CALL
                A["cv" if call else "pv"][k] += v
                if s.id.date.date() != d:
                    continue
                A["v0"][k] += v
                if not (ch.quote_bars.contains_key(s) and ch.contracts.contains_key(s)):
                    continue
                q = ch.quote_bars[s]
                if q.bid is None or q.ask is None or q.bid.close <= 0 or q.ask.close <= 0:
                    continue
                mid = (q.bid.close + q.ask.close) / 2
                sg = 1 if tb.close > mid else (-1 if tb.close < mid else 0)
                try:
                    dl = float(ch.contracts[s].greeks.delta)
                except Exception:
                    self.greek_fail += 1
                    continue
                if dl != dl:
                    continue
                A["agg"][k] += sg * v * dl
                A["adv"][k] += abs(v * dl)

    def _flush(self):
        d = self.day
        for t in UNDS:
            A = self.a[t]
            o, c = A["o"], A["c"]
            if o[0] != o[0]:
                self.skips["no_open"] = self.skips.get("no_open", 0) + 1
                continue
            last = next((x for x in reversed(c) if x == x), NAN)
            S = lambda key, lo, hi: sum(A[key][lo:hi])
            cv60, pv60 = S("cv", 0, 60), S("pv", 0, 60)
            cvd, pvd = S("cv", 0, N), S("pv", 0, N)
            tot90 = S("cv", 0, 90) + S("pv", 0, 90)
            pc60 = pv60 / cv60 if cv60 > 0 else NAN
            pcd = pvd / cvd if cvd > 0 else NAN
            s0 = S("v0", 0, 90) / tot90 if tot90 > 0 else NAN
            r = {"date": pd.Timestamp(d), "sym": t, "pc60": pc60, "pcd": pcd, "s0": s0,
                 "oc": (last / o[0] - 1) * 1e4 if last == last else NAN,
                 "tr90": (c[89] / o[0] - 1) * 1e4 if c[89] == c[89] else NAN}
            for k in DECS:
                ad = S("adv", k - 30, k)
                ref = c[k - 31] if k >= 31 else o[0]
                e = o[k]
                r[f"ag{k}"] = S("agg", k - 30, k) / ad if ad > 0 else NAN
                r[f"mom{k}"] = (c[k - 1] / ref - 1) * 1e4 if c[k - 1] == c[k - 1] and ref == ref else NAN
                for h in (30, 60):
                    x = o[k + h] if k + h < N else NAN
                    r[f"r{h}_{k}"] = (x / e - 1) * 1e4 if e == e and x == x else NAN
                r[f"eod{k}"] = (last / e - 1) * 1e4 if e == e and last == last else NAN
            self.rows.append(r)
        self._reset()

    def on_end_of_algorithm(self):
        if self.day is not None:
            self._flush()
        self.set_runtime_statistic("rows", str(len(self.rows)))
        if self.rows:
            df = pd.DataFrame(self.rows)
            try:  # rows for later checks: ObjectStore, not the log (100 KB cap)
                self.object_store.save("atlas-desk/scalp_flow_rows.csv", df.to_csv(index=False))
            except Exception as ex:
                self.set_runtime_statistic("object_store", f"failed: {ex}"[:190])
            # verdicts: runtime statistics land in the backtest JSON and are not counted against
            # the log cap; logged too. One statistic per line, under QC's ~200-character limit.
            for i, line in enumerate(analyze(df, COSTS)):
                self.log(line)
                self.set_runtime_statistic(f"L{i:02d}", line[:190])
        self.set_runtime_statistic("greek_fail", str(self.greek_fail))
        self.set_runtime_statistic("skips", ",".join(f"{k}={v}" for k, v in sorted(self.skips.items())) or "none")
