# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: event desk, Treasury auction RESULTS as next-session
# ZN direction (reports/strategy_drafts/EV-treasury-results-preregistration.md; GO from the head of desk
# 2026-12-22). Signals from TreasuryDirect (catalysts/treasury_results.csv), each vs the previous 6 same-
# tenor auctions, embedded below as date|tenor|sign(btc_rel)|sign(dealer_rel)|sign(indirect_rel).
#   R1 (primary): btc_rel > 0 long ZN, < 0 short.   R2: dealer_rel > 0 short, < 0 long.
#   R3: indirect_rel > 0 long, < 0 short.          Baseline: long ZN after every auction (same days).
# Trade: ZN front (back-adjusted, open-interest mapped, as qc/fut_treasury.py) from the 15:00 ET
# settlement on the auction day (2 h after the 13:00 results) to the next session's 15:00 ET settlement.
# QC labels ZN bars one hour early, so the 15:00 ET bar is the one QC stamps 14:00 (treasury_results.py
# pins this with a test). Cost: 1.7 bps round trip (config.FUTURES_EVENT_COST_BPS["ZN"]).
# Bar: n >= 80, mean > 0, t (clustered by week) >= 2 for R1 (>= 3 for R2/R3 if R1 fails), both halves
# > 0, ex-crash > 0, Welch t >= 1.5 vs the baseline. Per-tenor n / mean reported beside each rule.
# Window: discovery 2024-01-02..2025-06-30. Verdict numbers in runtime statistics only.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *
import pandas as pd
from odte_core import cell, welch_t

SIGNALS = "20240110|10y|1|1|-1;20240207|10y|1|-1|1;20240312|10y|-1|1|-1;20240410|10y|-1|1|-1;20240508|10y|-1|-1|-1;20240611|10y|1|-1|1;20240710|10y|1|-1|1;20240807|10y|-1|1|-1;20240911|10y|1|-1|1;20241009|10y|-1|-1|1;20241105|10y|1|1|-1;20241211|10y|1|-1|-1;20250107|10y|-1|1|-1;20250212|10y|-1|1|1;20250312|10y|1|-1|-1;20250409|10y|1|-1|1;20250506|10y|1|-1|1;20250611|10y|-1|-1|-1;20240123|2y|-1|-1|1;20240226|2y|-1|-1|1;20240325|2y|1|-1|1;20240423|2y|1|-1|1;20240528|2y|-1|1|-1;20240625|2y|1|-1|1;20240723|2y|1|-1|1;20240827|2y|1|-1|1;20240924|2y|-1|-1|1;20241028|2y|-1|1|-1;20241125|2y|1|-1|1;20241223|2y|1|-1|1;20250127|2y|-1|1|-1;20250224|2y|-1|-1|1;20250325|2y|1|-1|1;20250422|2y|-1|1|-1;20250527|2y|-1|-1|-1;20250624|2y|-1|1|-1;20240117|20y|-1|1|-1;20240221|20y|-1|1|-1;20240319|20y|1|-1|1;20240417|20y|1|-1|1;20240522|20y|-1|-1|1;20240618|20y|1|-1|1;20240717|20y|1|-1|1;20240821|20y|-1|-1|-1;20240917|20y|-1|1|-1;20241023|20y|-1|1|-1;20241120|20y|-1|1|-1;20241217|20y|-1|1|-1;20250122|20y|1|-1|1;20250219|20y|-1|1|-1;20250318|20y|1|-1|1;20250416|20y|1|1|1;20250521|20y|-1|1|1;20250616|20y|1|-1|-1;20240109|3y|-1|1|1;20240206|3y|-1|-1|1;20240311|3y|-1|-1|1;20240409|3y|-1|1|-1;20240507|3y|1|-1|1;20240610|3y|-1|1|1;20240709|3y|1|-1|-1;20240806|3y|-1|-1|-1;20240910|3y|1|-1|1;20241008|3y|-1|1|-1;20241104|3y|1|1|1;20241210|3y|1|-1|-1;20250106|3y|1|1|-1;20250211|3y|1|-1|1;20250311|3y|1|-1|-1;20250408|3y|-1|1|1;20250505|3y|-1|-1|-1;20250610|3y|-1|1|1;20240111|30y|-1|-1|1;20240208|30y|1|-1|1;20240313|30y|1|-1|1;20240411|30y|-1|1|-1;20240509|30y|1|-1|-1;20240613|30y|1|-1|1;20240711|30y|-1|1|-1;20240808|30y|-1|1|-1;20240912|30y|-1|-1|1;20241010|30y|1|-1|1;20241106|30y|1|-1|-1;20241212|30y|-1|-1|-1;20250108|30y|1|-1|-1;20250213|30y|-1|1|-1;20250313|30y|-1|1|-1;20250410|30y|-1|-1|-1;20250508|30y|-1|1|-1;20250612|30y|1|-1|1;20240124|5y|-1|1|-1;20240226|5y|-1|1|-1;20240326|5y|-1|-1|1;20240424|5y|-1|-1|1;20240528|5y|-1|1|-1;20240626|5y|-1|-1|1;20240724|5y|1|-1|1;20240828|5y|1|-1|1;20240925|5y|1|-1|1;20241028|5y|1|-1|1;20241126|5y|1|-1|-1;20241224|5y|1|-1|-1;20250127|5y|-1|-1|-1;20250326|5y|-1|1|1;20250423|5y|1|-1|-1;20250528|5y|-1|-1|1;20250625|5y|-1|-1|-1;20240125|7y|1|-1|1;20240227|7y|1|1|1;20240327|7y|1|-1|1;20240425|7y|-1|-1|-1;20240529|7y|-1|1|1;20240627|7y|1|-1|1;20240725|7y|1|-1|1;20240829|7y|-1|1|1;20240926|7y|1|-1|1;20241029|7y|1|-1|1;20241127|7y|1|-1|-1;20241226|7y|1|-1|1;20250128|7y|-1|1|-1;20250225|7y|-1|1|1;20250226|7y|-1|-1|-1;20250327|7y|-1|1|-1;20250424|7y|-1|1|-1;20250529|7y|1|-1|1;20250626|7y|-1|1|1"
COST_BPS = 1.7
ENTRY_LABEL = (14, 0)   # QC label of the 15:00 ET ZN bar
TENORS = ("2y", "3y", "5y", "7y", "10y", "20y", "30y")


class FutAuctionResults(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2023, 12, 15)
        self.set_end_date(2025, 7, 15)
        self.set_cash(100_000)
        f = self.add_future(Futures.Financials.Y_10_TREASURY_NOTE, Resolution.MINUTE,
                            data_normalization_mode=DataNormalizationMode.BACKWARDS_RATIO,
                            data_mapping_mode=DataMappingMode.OPEN_INTEREST, contract_depth_offset=0,
                            extended_market_hours=True)
        self.zn = f.symbol
        self.close = {}

    def on_data(self, slice):
        if slice.bars.contains_key(self.zn):
            b = slice.bars[self.zn]
            if (b.end_time.hour, b.end_time.minute) == ENTRY_LABEL:
                self.close[b.end_time.date()] = float(b.close)

    def on_end_of_algorithm(self):
        days = sorted(self.close)
        idx = {d: i for i, d in enumerate(days)}
        rows, miss = [], 0
        for tok in SIGNALS.split(";"):
            d, ten, sb, sd, si = tok.split("|")
            dd = pd.Timestamp(d).date()
            if dd not in idx or idx[dd] + 1 >= len(days):
                miss += 1
                continue
            i = idx[dd]
            g = (self.close[days[i + 1]] / self.close[dd] - 1) * 1e4
            rows.append({"d": dd, "ten": ten, "g": g, "R1": int(sb), "R2": -int(sd), "R3": int(si)})
        self.set_runtime_statistic("auctions", f"matched={len(rows)} missing_close={miss} closes={len(days)}")

        def xs(rule):
            out = []
            for r in rows:
                side = 1 if rule == "BASE" else r[rule]
                if side == 0:
                    continue
                net = (side * r["g"] - COST_BPS) / 1e4
                out.append((r["d"], net, net, 1.0, r["ten"]))
            return out

        def fmt(c):
            if c.get("n", 0) < 3:
                return f"n={c.get('n', 0)}"
            return (f"n={c['n']}/{c['weeks']}w mean={c['mean']*1e4:+.1f}bp t_wk={c['t']:.2f} hit={c['hit']*100:.0f}% "
                    f"h1={c['h1']*1e4:+.1f} h2={c['h2']*1e4:+.1f} exc={c['exc']*1e4:+.1f}")
        base = cell([x[:4] for x in xs("BASE")])
        self.set_runtime_statistic("BASE", fmt(base))
        for rule in ("R1", "R2", "R3"):
            x = xs(rule)
            c = cell([v[:4] for v in x])
            self.set_runtime_statistic(rule, fmt(c))
            self.set_runtime_statistic(f"{rule}.vs_base", f"welch_t={welch_t(c, base):.2f}")
            per = []
            for ten in TENORS:
                v = [y[1] for y in x if y[4] == ten]
                per.append(f"{ten}:{len(v)}/{(sum(v)/len(v)*1e4 if v else float('nan')):+.1f}")
            self.set_runtime_statistic(f"{rule}.tenor", " ".join(per))
