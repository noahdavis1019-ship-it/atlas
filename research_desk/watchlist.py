"""Nightly watchlist from the latest session.

Sections, in order of trust:
  1. VALIDATED rules (status validated / holdout_pass) that fired today with an
     decision at the close -> names for the next 1-5 sessions.
  2. VALIDATED rules with an open / or15 / pullback (pb_*) decision -> names with a catalyst after
     today's close; the pre-open conditions already known are shown, the rest
     (gap, first 15 minutes) must be checked tomorrow.
  3. RESEARCH ONLY: promising-but-unvalidated rules that fired today.
  4. CONTEXT: today's biggest catalyst moves and after-close news, no rule implied.
Nothing here is an order. If no rule is validated, the file says so plainly.
"""
from __future__ import annotations

from datetime import date
from typing import Dict, List

import pandas as pd

from research_desk import config, news as newsmod, tree as T

TRUSTED = ("validated", "holdout_pass")


def _rule_line(n: Dict) -> str:
    d = n["results"].get("discovery", {}).get("node", {})
    v = n["results"].get("validation", {}).get("node", {})
    return (f"`{n['id']}` {n['side']} {n['decision']}->{n['hold']} · discovery n={d.get('n')} "
            f"{d.get('mean_bps')}bps hit {d.get('hit')} · validation n={v.get('n')} {v.get('mean_bps')}bps")


def _matches(rows: pd.DataFrame, n: Dict) -> pd.DataFrame:
    try:
        T.validate_spec(n, rows.columns)
        return T.select(rows, n["filter"])
    except Exception:
        return rows.iloc[0:0]


def render(tree: Dict, feats: pd.DataFrame, news: pd.DataFrame, session: date) -> str:
    today = feats[pd.to_datetime(feats["date"]).dt.date == session] if not feats.empty else feats
    nodes = tree["nodes"]
    trusted = [n for n in nodes if n["status"] in TRUSTED]
    promising = [n for n in nodes if n["status"] == "promising"]
    L: List[str] = [f"# Watchlist for the sessions after {session:%a %Y-%m-%d}", "",
                    f"Catalyst events today with full features: {len(today)} · validated rules: {len(trusted)} · "
                    f"promising (unvalidated) rules: {len(promising)}", ""]

    L += ["## 1. Validated rules that fired today (decision at today's close)", ""]
    hits = 0
    for n in (x for x in trusted if x["decision"] == "close"):
        m = _matches(today, n)
        for _, r in m.iterrows():
            hits += 1
            L.append(f"- **{r['symbol']}** ({r['news_cat']}, gap {r['gap_pct']:+.1%}, day {r.get('day_ret_oc', float('nan')):+.1%}) "
                     f"→ {_rule_line(n)}")
    if not trusted:
        L.append("No rule has passed validation yet. Nothing in this file is a trade signal.")
    elif hits == 0:
        L.append("No validated close-decision rule fired today.")

    after = pd.DataFrame()
    if not news.empty:
        t = news["t"]
        after = news[(t.dt.date == session) & (t.dt.hour >= 16)].copy()
        if not after.empty:
            after["cat"] = after["headline"].map(newsmod.classify)
    L += ["", "## 2. Validated open / first-15-minute rules: names to check tomorrow", ""]
    pre_rules = [x for x in trusted if x["decision"] in ("open", "or15") or x["decision"].startswith("pb_")]
    if not pre_rules:
        L.append("None validated yet.")
    elif after.empty:
        L.append("No after-close news in the universe today.")
    else:
        for n in pre_rules:
            L.append(f"- Rule {_rule_line(n)}")
            L.append(f"  - condition: `{n['filter']}` (gap / first-15-minute terms checked at the open)")
        cats = after.groupby("symbol")["cat"].agg(newsmod.dominant)
        L.append("  - after-close catalysts: " + ", ".join(f"{s} ({c})" for s, c in cats.items()))

    L += ["", "## 3. Research only — promising rules that fired today (NOT validated)", ""]
    any3 = False
    for n in (x for x in promising if x["decision"] == "close"):
        for _, r in _matches(today, n).iterrows():
            any3 = True
            L.append(f"- {r['symbol']} → `{n['id']}` :: {n['filter']}")
    if not any3:
        L.append("None.")

    L += ["", "## 4. Context — today's largest catalyst moves (no rule implied)", ""]
    if not today.empty:
        top = today.reindex(today["gap_pct"].abs().sort_values(ascending=False).index).head(15)
        L.append("| symbol | catalyst | gap | open→close | above 50d EMA | 1h trend | 4h trend |")
        L.append("|---|---|---|---|---|---|---|")
        for _, r in top.iterrows():
            L.append(f"| {r['symbol']} | {r['news_cat']} | {r['gap_pct']:+.1%} | {r.get('day_ret_oc', float('nan')):+.1%} | "
                     f"{'yes' if r.get('pre_above_ema50') == 1 else 'no'} | {r.get('pre_h1_ema_spread', float('nan')):+.2%} | "
                     f"{r.get('pre_h4_ema_spread', float('nan')):+.2%} |")
    if not after.empty:
        L += ["", "After-close headlines (categorized):", ""]
        for _, r in after[after["cat"] != "other"].drop_duplicates("symbol").head(25).iterrows():
            L.append(f"- {r['symbol']} [{r['cat']}] {r['headline'][:140]}")
    return "\n".join(L) + "\n"


def write(tree: Dict, feats: pd.DataFrame, news: pd.DataFrame, session: date) -> str:
    out = config.REPORTS_DIR / "watchlist" / f"{session:%Y-%m-%d}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(tree, feats, news, session))
    return str(out)
