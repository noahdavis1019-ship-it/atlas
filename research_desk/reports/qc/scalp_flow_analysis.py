"""Local analysis of qc/scalp_flow*.py rows: the same pre-registered code QC runs
(research_desk/scalp_flow_stats.py), applied to logged rows (R|... lines), e.g. a partial log.

    python research_desk/reports/qc/scalp_flow_analysis.py research_desk/reports/qc/<run>.log.txt.gz [...]
"""
import json, sys
import pandas as pd

sys.path.insert(0, ".")
from research_desk import config, scalp_flow_stats as S

def parse(paths):
    rows = []
    for p in paths:
        if p.endswith(".gz"):
            import gzip
            lines = gzip.open(p, "rt").read().splitlines()
        else:
            lines = json.load(open(p)).get("logs", [])
        for line in lines:
            s = line if isinstance(line, str) else str(line)
            i = s.find("R|")
            if i < 0:
                continue
            f = s[i:].strip().split("|")
            r = {"date": pd.Timestamp(f[1]), "sym": f[2]}
            for kv in f[3:]:
                k, v = kv.split("=")
                if k.startswith("k") and k[1:].isdigit():
                    ag, mom, r30, r60, eod = (float(x) for x in v.split(","))
                    r.update({f"ag{k[1:]}": ag, f"mom{k[1:]}": mom, f"r30_{k[1:]}": r30,
                              f"r60_{k[1:]}": r60, f"eod{k[1:]}": eod})
                else:
                    r[k] = float(v)
            rows.append(r)
    return pd.DataFrame(rows).drop_duplicates(["date", "sym"]).sort_values(["sym", "date"])




if __name__ == "__main__":
    df = parse(sys.argv[1:])
    print("\n".join(S.analyze(df, {s: config.MICRO_COST_BPS[s] for s in ("SPY", "QQQ")})))
