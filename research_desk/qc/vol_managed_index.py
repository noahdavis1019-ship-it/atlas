# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: O1, volatility-managed index exposure.
# Pre-registered with the head of desk 2026-12-20 (approved 06:54 UTC, "published first"); this header and bar
# committed before any run.
# PUBLISHED (Moreira & Muir, "Volatility-Managed Portfolios", Journal of Finance 2017): at each month end,
#   weight for the next month w = c / RV, RV = the realized variance of daily returns over the month just ended
#   (sum of squared daily returns). c is set so the strategy's average weight equals the benchmark's (1.0x);
#   weights capped at 1.5x (head of desk). Spec from the published method as relayed by the head of desk; the
#   paper itself was not re-read for this file.
# TWEAK (pre-registered, judged only if the published version fails, then needs t >= 3): long 1.0x when SPY's
#   20-day realized vol at the close is below its trailing 252-day median, flat otherwise; re-checked daily.
# Underlying: SPY daily total-return closes (adjusted), standing in for MES; cost 0.5 bps of notional per unit of
#   weight changed (FUTURES_COST_BPS["SPY"] = MES round trip).
# BENCHMARK: constant exposure at the strategy's own average weight (timing must beat exposure).
# BAR (pre-registered): over 2022-12-01..2026-11-30 AND in each half (2022-12..2024-11 / 2024-12..2026-11):
#   CAGR / maxDD above the benchmark's, and CAGR above the benchmark scaled to the strategy's maxDD. Context:
#   t of the monthly return difference (strategy - benchmark), the tweak's numbers, average and max weight.
# Runtime statistics only. Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import math

CAP = 1.5
COST = 0.5e-4
VOL_WIN, MED_WIN = 20, 252
START, END = date(2022, 12, 1), date(2026, 11, 30)
H1_END = date(2024, 11, 30)


def stats(rets):
    """rets: list of (date, daily return). CAGR, maxDD (positive), CAGR/DD."""
    if len(rets) < 20:
        return None
    eq = peak = 1.0
    dd = 0.0
    for _, r in rets:
        eq *= 1 + r
        peak = max(peak, eq)
        dd = max(dd, 1 - eq / peak)
    yrs = (rets[-1][0] - rets[0][0]).days / 365.25
    cagr = eq ** (1 / yrs) - 1 if yrs > 0 else float("nan")
    return {"cagr": cagr, "dd": dd, "ratio": cagr / dd if dd > 0 else float("nan")}


def matched(bench_rets, scale):
    return [(d, scale * r) for d, r in bench_rets]


class VolManagedIndex(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2026, 11, 30)
        self.set_end_date(2026, 11, 30)
        self.set_cash(100_000)
        self.spy = self.add_equity("SPY", Resolution.DAILY).symbol

    def on_end_of_algorithm(self):
        h = self.history(self.spy, datetime(2021, 6, 1), datetime(2026, 12, 1), Resolution.DAILY)
        closes = [(t[-1].date() if isinstance(t, tuple) else t.date(), float(c)) for t, c in h["close"].items()]
        days = [d for d, _ in closes]
        px = [c for _, c in closes]
        r = [px[i] / px[i - 1] - 1 for i in range(1, len(px))]
        d = days[1:]
        # PUBLISHED: monthly weights from the previous month's realized variance
        month = lambda x: (x.year, x.month)
        rv = {}
        for di, ri in zip(d, r):
            rv[month(di)] = rv.get(month(di), 0.0) + ri * ri
        months = sorted(rv)
        prev = {m: months[i - 1] for i, m in enumerate(months) if i > 0}
        raw = {}
        for di in d:
            pm = prev.get(month(di))
            if pm and rv[pm] > 0 and START <= di <= END:
                raw[di] = 1.0 / rv[pm]
        mean_raw = sum(raw.values()) / len(raw)
        w = {di: min(CAP, v / mean_raw) for di, v in raw.items()}     # c: average weight 1.0 before the cap
        # TWEAK: daily binary on 20-day realized vol vs its trailing 252-day median (close t -> weight for t+1)
        vol = {}
        for i in range(VOL_WIN, len(r)):
            vol[d[i]] = math.sqrt(sum(x * x for x in r[i - VOL_WIN + 1:i + 1]) / VOL_WIN)
        vd = sorted(vol)
        wt = {}
        for i in range(MED_WIN, len(vd) - 1):
            hist = sorted(vol[x] for x in vd[i - MED_WIN:i])
            med = hist[len(hist) // 2]
            nxt = vd[i + 1]
            if START <= nxt <= END:
                wt[nxt] = 1.0 if vol[vd[i]] < med else 0.0
        for name, wmap in (("PUB", w), ("TWEAK", wt)):
            sr, br = [], []
            avg = sum(wmap.values()) / len(wmap)
            last = None
            for di, ri in zip(d, r):
                if di not in wmap:
                    continue
                wi = wmap[di]
                cost = COST * abs(wi - (last if last is not None else wi))
                sr.append((di, wi * ri - cost))
                br.append((di, avg * ri))
                last = wi
            for lab, lo, hi in (("full", START, END), ("h1", START, H1_END), ("h2", H1_END + timedelta(days=1), END)):
                s = stats([x for x in sr if lo <= x[0] <= hi])
                b = stats([x for x in br if lo <= x[0] <= hi])
                if not s or not b:
                    continue
                scale = s["dd"] / b["dd"] if b["dd"] > 0 else float("nan")
                bm = stats(matched([x for x in br if lo <= x[0] <= hi], scale))
                ok = s["ratio"] > b["ratio"] and bm and s["cagr"] > bm["cagr"]
                self.set_runtime_statistic(f"{name}.{lab}", f"CAGR={s['cagr']*100:+.2f}% DD={s['dd']*100:.2f}% "
                                           f"ratio={s['ratio']:.3f} | bench({avg:.2f}x) CAGR={b['cagr']*100:+.2f}% "
                                           f"DD={b['dd']*100:.2f}% ratio={b['ratio']:.3f} | bench@DD "
                                           f"CAGR={bm['cagr']*100:+.2f}% -> {'beats' if ok else 'no'}")
                setattr(self, f"_{name}_{lab}", ok)
            mo = {}
            for (di, a), (_, b_) in zip(sr, br):
                mo.setdefault(month(di), [0.0, 0.0])
                mo[month(di)][0] += a
                mo[month(di)][1] += b_
            diffs = [a - b_ for a, b_ in mo.values()]
            n = len(diffs)
            mdf = sum(diffs) / n
            sd = math.sqrt(sum((x - mdf) ** 2 for x in diffs) / (n - 1)) if n > 1 else float("nan")
            self.set_runtime_statistic(f"{name}.monthly_diff", f"n={n} mean={mdf*100:+.3f}% t={mdf / (sd / math.sqrt(n)):.2f}")
            self.set_runtime_statistic(f"{name}.weights", f"avg={avg:.3f} max={max(wmap.values()):.3f} "
                                       f"capped={sum(1 for v in wmap.values() if v >= CAP - 1e-9)}")
            verdict = all(getattr(self, f"_{name}_{k}", False) for k in ("full", "h1", "h2"))
            self.set_runtime_statistic(f"BAR.{name}", "PASS" if verdict else "FAIL")
