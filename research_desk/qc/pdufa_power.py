# QuantConnect (LEAN) POWER CHECK, no orders, no returns: PDUFA target dates (E4, own idea) on
# liquid names with options. Events: (ticker, PDUFA date) parsed from 8-Ks that mention "PDUFA"
# (EDGAR full-text search 2023-07..2025-06; regex "PDUFA ... <Month D, YYYY>" within 160 chars), date
# in discovery 2024-01-02..2025-06-30. Checked 7 calendar days (~5 sessions) before the date: price
# >= $10, 20-day ADV >= $20M, options listed. Rule: return test only if QUALIFY >= 80.
# Research only: runs on QuantConnect, never on the Atlas account.
from AlgorithmImports import *

EVENTS = "ABEO:20240525;ABEO:20250429;ADAP:20240318;ADAP:20240804;AGIO:20240820;AKBA:20240327;ALDX:20250402;ALNY:20241231;ALNY:20250225;ALNY:20250323;ALNY:20250328;AMGN:20240612;AMGN:20240621;AMGN:20241017;AMGN:20250403;APLT:20240828;APLT:20241128;AQST:20240428;ARQT:20240707;ARQT:20250522;ATRA:20250115;AUTL:20241116;AXSM:20250131;BBIO:20241129;CKPT:20240103;CKPT:20241228;CPRX:20240604;CRSP:20240330;CTOR:20240813;CTXR:20240813;DAWN:20240430;DERM:20241104;DVAX:20240513;ESPR:20240331;ETON:20250228;ETON:20250528;EXEL:20250403;EYEN:20240304;GILD:20240814;GILD:20250619;HALO:20240621;HALO:20240913;HALO:20241229;HALO:20250228;HRMY:20240621;HRMY:20241001;HRMY:20250115;HRTX:20240123;HRTX:20240923;IBRX:20240423;IONS:20241219;IOVA:20240224;ITRM:20240531;ITRM:20241025;JAZZ:20241129;KALV:20250617;LQDA:20240124;LQDA:20250524;LXRX:20241220;MDGL:20240314;MIRM:20240313;MIRM:20241228;MIRM:20250328;MIST:20240526;MIST:20250225;MIST:20250327;MRK:20240326;MRK:20240617;MRK:20240626;MRK:20250610;MRK:20250623;MRNA:20240512;MRNA:20250531;MRNA:20250612;NBIX:20240430;NBIX:20241229;OGN:20250312;OMER:20250506;OPTN:20240316;PFE:20240509;PHAT:20240719;REGN:20240331;REGN:20250420;REPL:20250522;RPRX:20250403;RYTM:20241226;SCPH:20250306;SLNO:20241227;SLNO:20250327;SNDX:20240828;SNDX:20240926;SNDX:20241226;SPRY:20241002;SPRY:20250306;SUPN:20240405;SUPN:20250201;SWTX:20250228;TVTX:20240905;UNCY:20250628;URGN:20250613;UTHR:20240124;VERA:20250331;VNDA:20240207;VNDA:20240304;VNDA:20240402;VNDA:20240918;VRNA:20240626;VRTX:20250102;VRTX:20250130;VSTM:20250630;ZLAB:20240331;ZLAB:20240615;ZLAB:20240621;ZLAB:20240926;ZVRA:20240621;ZVRA:20240921;ZYME:20241129"
PRICE_MIN, ADV_MIN = 10.0, 20e6


class PdufaPower(QCAlgorithm):
    def initialize(self):
        self.set_start_date(2023, 12, 1)
        self.set_end_date(2025, 6, 30)
        self.set_cash(1_000_000)
        self.cnt, self.sym, self.checks, self.names = {}, {}, {}, set()
        for tok in EVENTS.split(";"):
            t, d = tok.split(":")
            dd = date(int(d[:4]), int(d[4:6]), int(d[6:8]))
            self.checks.setdefault(dd - timedelta(days=7), []).append(t)
            self.names.add(t)
        for t in self.names:
            try:
                self.sym[t] = self.add_equity(t, Resolution.DAILY, data_normalization_mode=DataNormalizationMode.RAW).symbol
            except Exception:
                self._c("unresolved")
        self.ok_names = set()
        self.schedule.on(self.date_rules.every_day(), self.time_rules.at(10, 0), self.daily)

    def _c(self, k):
        self.cnt[k] = self.cnt.get(k, 0) + 1

    def daily(self):
        today = self.time.date()
        for k in [k for k in self.checks if k <= today]:
            for t in self.checks.pop(k):
                s = self.sym.get(t)
                h = self.history(s, 20, Resolution.DAILY) if s is not None else None
                if h is None or h.empty:
                    self._c("no_data")
                    continue
                self._c("checked")
                px, adv = float(h["close"].iloc[-1]), float((h["close"] * h["volume"]).mean())
                if px >= PRICE_MIN and adv >= ADV_MIN:
                    self._c("liquid")
                    try:
                        opt = len(list(self.option_chain(s))) > 0
                    except Exception:
                        opt = False
                    if opt:
                        self._c("QUALIFY")
                        self.ok_names.add(t)

    def on_end_of_algorithm(self):
        self.set_runtime_statistic("E4", " ".join(f"{k}={v}" for k, v in sorted(self.cnt.items())) or "none")
        self.set_runtime_statistic("E4_names", f"{len(self.ok_names)}: " + ",".join(sorted(self.ok_names))[:180])
