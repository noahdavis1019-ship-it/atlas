"""Adversarial audit (swing desk, 2026-12-18) of event-desk options test 1 (qc/ev_earnings_iv.py).
Question: are all embedded "earnings" events scheduled? 8-K Item 2.02 also covers UNSCHEDULED results
(pre-announcements, guidance cuts, restatements). The algorithm enters at the close before the filing;
for an unscheduled filing that date is not known in advance, so entering then is lookahead. It also
puts such filings into each name's "last 8 earnings moves".
Proxy for unscheduled: two events for the same name < 50 days apart (quarterly earnings are ~90 apart).
Second check: the backtest starts 2023-01-01 and events start 2022-01, so a 2023 event can have 8 prior
entries only if the name had extra (off-cycle) filings: the "PRE2023" cells are all such names.
Run: python3 research_desk/reports/qc/2026-12-18-ev_earnings_iv-events_audit.py"""
import re, datetime as dt
from collections import defaultdict

src = open("research_desk/qc/ev_earnings_iv.py").read()
ev = re.search(r'EVENTS\s*=\s*"([^"]+)"', src).group(1)
E = defaultdict(list)
for t in ev.split(";"):
    s, r = t.split(":")
    E[s].append(dt.date(int(r[:4]), int(r[4:6]), int(r[6:8])))
pairs = []
for s, ds in E.items():
    ds.sort()
    pairs += [(s, a, b) for a, b in zip(ds, ds[1:]) if (b - a).days < 50]
D0, D1 = dt.date(2024, 1, 2), dt.date(2025, 6, 30)
names_off = {s for s, a, b in pairs}
disc = [d for s, ds in E.items() for d in ds if D0 <= d <= D1]
disc_off = [(s, d) for s, ds in E.items() for d in ds if D0 <= d <= D1 and any(s == p and d in (a, b) for p, a, b in pairs)]
print(f"names {len(E)}, events {sum(map(len, E.values()))}, same-name pairs < 50 days apart {len(pairs)} "
      f"({len(names_off)} names)")
print(f"discovery-window events {len(disc)}, of which in a < 50-day pair {len(disc_off)} ({len(disc_off) / len(disc):.1%})")
n23 = sum(1 for s, ds in E.items() for i, d in enumerate(ds) if d.year == 2023 and i >= 8)
print(f"2023 events with >= 8 prior entries (all need >= 1 off-cycle filing in their history): {n23}")
print("examples:", [(s, str(a), str(b)) for s, a, b in pairs[:10]])
