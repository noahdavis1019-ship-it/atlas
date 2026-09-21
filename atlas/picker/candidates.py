"""
atlas/picker/candidates.py — Record candidates we evaluated but did not take.

Rule 1's one stated exception: a candidate we did not take has no Alpaca record,
so the repo is the record. Every symbol the nightly evaluates and does not buy
gets a file.

Schema is the v1 vault's frontmatter, minus outcome fields — those cannot be known
at write time and a null is a lie we will later mistake for a measurement.

Write to `candidates/YYYY-MM-DD/TICKER-YYYY-MM-DD.md`.
Frontmatter fields: ticker, date, strategy, rank, score, entry_price_ref, sector,
reason_not_taken.

reason_not_taken is a closed set: ranked_below_cutoff, position_limit_reached,
already_held, order_refused. Any other value is a bug, not a new category.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import TypedDict, NotRequired


class Candidate(TypedDict):
    """A symbol evaluated but not entered."""
    ticker: str
    date: str  # YYYY-MM-DD - scan session date
    signal_bar_date: str  # T-2: YYYY-MM-DD - date of completed bar signal fired on
    strategy: str
    rank: int
    score: float
    entry_price_ref: float
    sector: NotRequired[str]  # S-2: Optional field, omit when not known
    reason_not_taken: str


# Closed set of refusal reasons — any other value is a bug
VALID_REASONS = frozenset([
    "ranked_below_cutoff",
    "position_limit_reached",
    "already_held",
    "order_refused",
    "market_closed"  # Q-3: Seven-day scanning - weekend/holiday runs
])

# Banned outcome fields — never write these (rule 2)
BANNED_FIELDS = frozenset([
    "pnl_pct",
    "r_multiple",
    "outcome",
    "win",
    "exit_price"
])


def write_candidate(candidate: Candidate, base_dir: Path | str = "candidates") -> Path:
    """Write a candidate file to candidates/YYYY-MM-DD/TICKER-YYYY-MM-DD.md.

    Args:
        candidate: The candidate record to write
        base_dir: Base directory for candidates (default: "candidates")

    Returns:
        Path to the written file

    Raises:
        ValueError: If reason_not_taken is not in the closed set
    """
    # Validate reason_not_taken is in closed set
    reason = candidate["reason_not_taken"]
    if reason not in VALID_REASONS:
        raise ValueError(
            f"Invalid reason_not_taken: {reason!r}. "
            f"Must be one of: {', '.join(sorted(VALID_REASONS))}"
        )

    # Build path: candidates/YYYY-MM-DD/TICKER-YYYY-MM-DD.md
    date = candidate["date"]
    ticker = candidate["ticker"]

    base = Path(base_dir)
    day_dir = base / date
    day_dir.mkdir(parents=True, exist_ok=True)

    filepath = day_dir / f"{ticker}-{date}.md"

    # Write frontmatter (YAML) + empty body
    # Do NOT write any outcome fields — those are computed on read in Q-4
    # R-6: Omit sector field when not known (don't write placeholders)
    # T-2: signal_bar_date is the date of the completed bar used for scoring
    with filepath.open("w") as f:
        f.write("---\n")
        f.write(f"ticker: {candidate['ticker']}\n")
        f.write(f"date: {candidate['date']}\n")
        f.write(f"signal_bar_date: {candidate['signal_bar_date']}\n")
        f.write(f"strategy: {candidate['strategy']}\n")
        f.write(f"rank: {candidate['rank']}\n")
        f.write(f"score: {candidate['score']}\n")
        f.write(f"entry_price_ref: {candidate['entry_price_ref']}\n")
        if "sector" in candidate and candidate["sector"]:
            f.write(f"sector: {candidate['sector']}\n")
        f.write(f"reason_not_taken: {candidate['reason_not_taken']}\n")
        f.write("---\n\n")
        f.write(f"# {ticker} — {date}\n\n")
        f.write(f"Strategy: {candidate['strategy']}\n")
        f.write(f"Rank: {candidate['rank']}\n")
        f.write(f"Score: {candidate['score']:.4f}\n")
        f.write(f"Entry price reference: ${candidate['entry_price_ref']:.2f}\n")
        if "sector" in candidate and candidate["sector"]:
            f.write(f"Sector: {candidate['sector']}\n")
        f.write(f"\n**Not taken:** {reason}\n")

    return filepath


def record_candidates(
    evaluated: list[dict],
    entered: set[str],
    session: str,  # YYYY-MM-DD
    base_dir: Path | str = "candidates",
    signal_bar_date: str | None = None  # T-2: Override signal bar date, or compute from session
) -> int:
    """Record all evaluated symbols that were not entered.

    Args:
        evaluated: List of all symbols evaluated (with strategy, rank, score, etc.)
        entered: Set of ticker symbols that were entered
        session: Trading session date (YYYY-MM-DD)
        base_dir: Base directory for candidates
        signal_bar_date: T-2: Date of completed bar signal fired on. If None, computed
                        as most recent weekday before or equal to session.

    Returns:
        Number of candidate files written (should equal len(evaluated) - len(entered))

    Raises:
        RuntimeError: T-3 guard - if called from a test with repo's candidates/ directory
    """
    # T-3: Guard like rule-4 guard - tests must use tmp_path, not repo's candidates/
    # Prevents tests from writing to the real candidates/ directory
    if os.getenv("PYTEST_CURRENT_TEST") and str(base_dir) == "candidates":
        raise RuntimeError(
            "T-3: Tests must not write to repo's candidates/ directory. "
            "Use base_dir=tmp_path / 'candidates' or monkeypatch record_candidates."
        )

    # T-2: Compute signal_bar_date if not provided
    # signal_bar_date = most recent trading day on or before session
    # For Sunday scan: Friday. For Monday-Friday scan: same day.
    if signal_bar_date is None:
        from datetime import datetime, timedelta
        session_date = datetime.strptime(session, "%Y-%m-%d").date()
        # Find most recent weekday (Mon-Fri)
        # weekday(): Mon=0, Tue=1, ..., Fri=4, Sat=5, Sun=6
        if session_date.weekday() == 6:  # Sunday
            signal_bar_date = (session_date - timedelta(days=2)).strftime("%Y-%m-%d")  # Friday
        elif session_date.weekday() == 5:  # Saturday
            signal_bar_date = (session_date - timedelta(days=1)).strftime("%Y-%m-%d")  # Friday
        else:  # Weekday
            signal_bar_date = session  # Same day

    count = 0

    for symbol_data in evaluated:
        ticker = symbol_data["ticker"]

        # Skip symbols that were entered
        if ticker in entered:
            continue

        candidate: Candidate = {
            "ticker": ticker,
            "date": session,
            "signal_bar_date": signal_bar_date,
            "strategy": symbol_data["strategy"],
            "rank": symbol_data["rank"],
            "score": symbol_data["score"],
            "entry_price_ref": symbol_data["entry_price_ref"],
            "reason_not_taken": symbol_data["reason_not_taken"]
        }

        # R-6: Only add sector if it exists and is not empty (don't write placeholders)
        if "sector" in symbol_data and symbol_data["sector"]:
            candidate["sector"] = symbol_data["sector"]

        write_candidate(candidate, base_dir)
        count += 1

    return count
