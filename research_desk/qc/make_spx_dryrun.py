"""Build qc/spx_settle_dryrun.py from qc/ev_spx_settle_val.py: the same code, run on 2024-01 for
COUNTS ONLY (days, skips by reason, quoted spreads of the legs the trade would use). No P&L is
computed or logged, so the single validation pass is not spent on a tradeability rule that refuses
every day. tests/test_ev_spx_settle_val.py checks the two files stay identical apart from this."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
VAL, DRY = HERE / "ev_spx_settle_val.py", HERE / "spx_settle_dryrun.py"
WINDOW = ("START, END = date(2025, 7, 1), date(2025, 12, 31)",
          "START, END = date(2024, 1, 2), date(2024, 1, 31)  # DRY RUN window (discovery): counts only")
HEAD = ("# QuantConnect (LEAN) MEASUREMENT algorithm, no orders: SPX 0DTE settle test, VALIDATION ONLY.",
        "# DRY RUN of ev_spx_settle_val.py (built by make_spx_dryrun.py): counts and spreads only, no P&L.")
END_MARK = "    def on_end_of_algorithm(self):"
COUNTS = '''    def on_end_of_algorithm(self):  # DRY RUN: counts only, no returns
        self.log(f"DRY,days_traded={len(self.rows)},skips=" + ",".join(f"{k}={v}" for k, v in sorted(self.skips.items())))
        for leg, v in self.spreads.items():
            if v:
                self.log(f"DRY,SPREAD,1400,{leg},median=${statistics.median(v):.2f},p90=${sorted(v)[int(0.9*(len(v)-1))]:.2f},n={len(v)}")
        self.set_runtime_statistic("days_traded", str(len(self.rows)))
        self.set_runtime_statistic("skips", ",".join(f"{k}={v}" for k, v in sorted(self.skips.items()))[:199] or "none")
        for leg, v in self.spreads.items():  # runtime statistics: outside QC's 100 KB/day log cap
            self.set_runtime_statistic(f"SPREAD.1400.{leg}", f"median=${statistics.median(v):.2f} p90=${sorted(v)[int(0.9*(len(v)-1))]:.2f} n={len(v)}" if v else "n=0")
'''


def build(src: str) -> str:
    for a, b in (WINDOW, HEAD):
        assert src.count(a) == 1, a
        src = src.replace(a, b)
    return src[:src.index(END_MARK)] + COUNTS


if __name__ == "__main__":
    DRY.write_text(build(VAL.read_text()))
    print(f"wrote {DRY}")
