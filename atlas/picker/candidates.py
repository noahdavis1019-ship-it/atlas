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
    """A symbol evaluated (entered or not entered).

    V-4: EVERY crossing gets a candidate file.
    - taken: true → entered (submitted order, filled or pending)
    - taken: false → not entered (reason_not_taken explains why)
    M-1: selection_seed added for reproducibility of random selection
    """
    ticker: str
    date: str  # YYYY-MM-DD - scan session date
    signal_bar_date: str  # T-2: YYYY-MM-DD - date of completed bar signal fired on
    strategy: str
    strategy_version: str  # V-2: e.g., "willr_oversold@1", bumped on any entry/exit/filter/ranking change
    rank: int
    score: float
    entry_price_ref: float
    taken: bool  # V-4: true = entered (order submitted), false = not entered
    sector: NotRequired[str]  # S-2: Optional field, omit when not known
    features: NotRequired[dict[str, any]]  # V-3: Characteristics from atlas.picker.features, omit if not computed
    reason_not_taken: NotRequired[str]  # V-4: Only present when taken=false
    selection_seed: NotRequired[int]  # M-1: Random selection seed (hash of session date)


# M-1: Closed set of refusal reasons — any other value is a bug
VALID_REASONS = frozenset([
    "ranked_below_cutoff",      # Legacy (pre M-1): ranked lower than cutoff
    "position_limit_reached",    # Legacy: never used (superseded by book_full)
    "already_held",              # Legacy: symbol already in portfolio
    "order_refused",             # Broker or sizing refused the order
    "market_closed",             # Q-3: Seven-day scanning - weekend/holiday runs
    "book_full",                 # M-1: MAX_POSITION_COUNT (5) positions already held
    "not_selected",              # M-1: Random selection did not pick this signal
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

    V-4: EVERY crossing gets a candidate file.
    - taken: true → entered (no reason_not_taken field)
    - taken: false → not entered (reason_not_taken required and validated)

    Args:
        candidate: The candidate record to write
        base_dir: Base directory for candidates (default: "candidates")

    Returns:
        Path to the written file

    Raises:
        ValueError: If reason_not_taken is invalid or missing when taken=false
    """
    # V-4: Validate taken field logic
    taken = candidate["taken"]
    reason = candidate.get("reason_not_taken")

    if not taken:
        # taken: false → reason_not_taken is REQUIRED and must be in closed set
        if reason is None:
            raise ValueError(
                "reason_not_taken is required when taken=false"
            )
        if reason not in VALID_REASONS:
            raise ValueError(
                f"Invalid reason_not_taken: {reason!r}. "
                f"Must be one of: {', '.join(sorted(VALID_REASONS))}"
            )
    else:
        # taken: true → reason_not_taken must NOT be present
        if reason is not None:
            raise ValueError(
                f"reason_not_taken must not be present when taken=true (got {reason!r})"
            )

    # CC-4: Validate features mapping does not contain banned outcome fields
    # Features describe characteristics (what a setup looks like), never outcomes (what happened)
    if "features" in candidate and candidate["features"]:
        features = candidate["features"]
        banned_in_features = BANNED_FIELDS & features.keys()
        if banned_in_features:
            raise ValueError(
                f"Banned field(s) {sorted(banned_in_features)} found in features mapping. "
                f"Features must describe characteristics, not outcomes."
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
    # V-4: Write taken field; conditionally write reason_not_taken
    with filepath.open("w") as f:
        f.write("---\n")
        f.write(f"ticker: {candidate['ticker']}\n")
        f.write(f"date: {candidate['date']}\n")
        f.write(f"signal_bar_date: {candidate['signal_bar_date']}\n")
        f.write(f"strategy: {candidate['strategy']}\n")
        f.write(f"strategy_version: {candidate['strategy_version']}\n")
        f.write(f"rank: {candidate['rank']}\n")
        f.write(f"score: {candidate['score']}\n")
        f.write(f"entry_price_ref: {candidate['entry_price_ref']}\n")
        f.write(f"taken: {str(taken).lower()}\n")  # V-4: Python bool → YAML bool (true/false)
        if "sector" in candidate and candidate["sector"]:
            f.write(f"sector: {candidate['sector']}\n")
        # M-1: Write selection_seed if present
        if "selection_seed" in candidate and candidate["selection_seed"] is not None:
            f.write(f"selection_seed: {candidate['selection_seed']}\n")
        # V-3: Write features mapping if present
        if "features" in candidate and candidate["features"]:
            f.write("features:\n")
            for key, value in sorted(candidate["features"].items()):
                f.write(f"  {key}: {value}\n")
        # V-4: Only write reason_not_taken if taken=false
        if not taken and reason:
            f.write(f"reason_not_taken: {reason}\n")
        f.write("---\n\n")
        f.write(f"# {ticker} — {date}\n\n")
        f.write(f"Strategy: {candidate['strategy']}\n")
        f.write(f"Rank: {candidate['rank']}\n")
        f.write(f"Score: {candidate['score']:.4f}\n")
        f.write(f"Entry price reference: ${candidate['entry_price_ref']:.2f}\n")
        if "sector" in candidate and candidate["sector"]:
            f.write(f"Sector: {candidate['sector']}\n")
        # V-4: Only write "Not taken" body section if taken=false
        if not taken and reason:
            f.write(f"\n**Not taken:** {reason}\n")
        else:
            f.write(f"\n**Taken:** Order submitted\n")

    return filepath


def record_candidates(
    evaluated: list[dict],
    entered: set[str],
    session: str,  # YYYY-MM-DD
    base_dir: Path | str | None = None,  # U-6: Now defaults to None, resolved to config.candidates_dir()
    signal_bar_date: str | None = None  # T-2: Override signal bar date, or compute from session
) -> int:
    """V-4: Record ALL evaluated symbols (entered and not entered).

    EVERY crossing gets a candidate file:
    - entered symbols → taken: true (no reason_not_taken)
    - not entered symbols → taken: false (reason_not_taken required)

    Args:
        evaluated: List of all symbols evaluated (with strategy, rank, score, etc.)
        entered: Set of ticker symbols that were entered
        session: Trading session date (YYYY-MM-DD)
        base_dir: Base directory for candidates. Defaults to config.candidates_dir()
        signal_bar_date: T-2: Date of completed bar signal fired on. If None, computed
                        as most recent weekday before or equal to session.

    Returns:
        Number of candidate files written (equals len(evaluated))
    """
    # U-6: Get candidates dir from config if not specified
    # Config handles the pytest guard, so no PYTEST_CURRENT_TEST check needed here
    if base_dir is None:
        from atlas import config
        base_dir = config.candidates_dir()

    count = 0

    for symbol_data in evaluated:
        ticker = symbol_data["ticker"]

        # V-4: Determine if this symbol was entered
        was_entered = ticker in entered

        # U-7: signal_bar_date comes from symbol_data (required) or signal_bar_date param
        # No fallback - scanner must provide signal_bar_date
        sbd = symbol_data.get("signal_bar_date", signal_bar_date)
        if sbd is None:
            raise ValueError(
                f"signal_bar_date missing for {symbol_data.get('ticker', 'UNKNOWN')}. "
                f"Scanner must provide signal_bar_date in symbol_data."
            )

        # X-1: Guard against future bar leakage - signal cannot come from after scan date
        if sbd > session:
            raise ValueError(
                f"signal_bar_date={sbd} > session={session} for {ticker}. "
                f"Signal cannot come from a bar after the scan date."
            )

        # V-4: Build candidate dict with taken field
        candidate: Candidate = {
            "ticker": ticker,
            "date": session,
            "signal_bar_date": sbd,
            "strategy": symbol_data["strategy"],
            "strategy_version": symbol_data["strategy_version"],  # V-2: Version tracking
            "rank": symbol_data["rank"],
            "score": symbol_data["score"],
            "entry_price_ref": symbol_data["entry_price_ref"],
            "taken": was_entered,  # V-4: true if entered, false otherwise
        }

        # V-4: Only add reason_not_taken if NOT entered
        if not was_entered:
            # reason_not_taken must be present in symbol_data for non-entered symbols
            if "reason_not_taken" not in symbol_data:
                raise ValueError(
                    f"reason_not_taken missing for non-entered symbol {ticker}. "
                    f"Non-entered symbols must have a reason."
                )
            candidate["reason_not_taken"] = symbol_data["reason_not_taken"]

        # R-6: Only add sector if it exists and is not empty (don't write placeholders)
        if "sector" in symbol_data and symbol_data["sector"]:
            candidate["sector"] = symbol_data["sector"]

        # M-1: Add selection_seed if present
        if "selection_seed" in symbol_data and symbol_data["selection_seed"] is not None:
            candidate["selection_seed"] = symbol_data["selection_seed"]

        # V-3: Only add features if present and not empty
        if "features" in symbol_data and symbol_data["features"]:
            candidate["features"] = symbol_data["features"]

        write_candidate(candidate, base_dir)
        count += 1

    return count
