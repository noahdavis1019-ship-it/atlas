"""
atlas/picker/opportunity.py — Learning loop's read side.

Computed, never stored (rule 2). For a window, join the candidate files against
Alpaca's filled orders and bar data to measure:
- taken vs not-taken forward return at the strategy's hold horizon
- Spearman rank correlation between our rank and realized forward return
- count of candidates whose forward bars are missing (rule 6: missing ≠ zero)
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import yaml

from atlas.data import bars
from atlas.record.store import Store


def compute_opportunity(
    store: Store,
    since: str,  # YYYY-MM-DD
    candidates_dir: Path | str = "candidates"
) -> Dict:
    """Compute forward return analytics from candidate files.

    Joins candidate files against:
    - Alpaca filled orders (from store) to identify taken vs not-taken
    - Bar data to compute forward return at strategy hold horizon

    Args:
        store: Store instance for reading filled orders
        since: Start date (YYYY-MM-DD) for candidate window
        candidates_dir: Base directory for candidate files

    Returns:
        Dict with:
            taken_returns: List[float] - forward returns for taken candidates
            not_taken_returns: List[float] - forward returns for not-taken candidates
            rank_correlation: float - Spearman correlation between rank and forward return
            correlation_n: int - number of candidates used in correlation (excludes missing bars)
            correlation_p: float - p-value for correlation
            missing_bars_count: int - candidates with missing forward bars
            total_candidates: int - total candidates evaluated
    """
    from scipy.stats import spearmanr

    base_dir = Path(candidates_dir)

    # Load all candidate files since the given date
    since_date = datetime.strptime(since, "%Y-%m-%d").date()
    candidates = []

    for day_dir in sorted(base_dir.glob("*")):
        if not day_dir.is_dir():
            continue

        try:
            day = datetime.strptime(day_dir.name, "%Y-%m-%d").date()
        except ValueError:
            continue

        if day < since_date:
            continue

        # Load all candidate files for this day
        for cand_file in day_dir.glob("*.md"):
            frontmatter = _parse_frontmatter(cand_file)
            if frontmatter:
                candidates.append(frontmatter)

    # Get all filled orders from store (to identify taken candidates)
    fills = store.fills()

    # Build set of (ticker, date) tuples for fills (buy side only, which is entry)
    filled_symbols = set()
    for fill in fills:
        if fill["side"] == "buy":
            # Extract date from filled_at timestamp (YYYY-MM-DDTHH:MM:SS...)
            fill_date = fill["filled_at"][:10]  # YYYY-MM-DD
            filled_symbols.add((fill["symbol"], fill_date))

    # V-4: Read 'taken' field from candidate files and cross-check against Alpaca fills
    # Any disagreement is its own counted line
    taken_candidates = []
    not_taken_candidates = []
    disagreement_taken_not_filled = []  # V-4: marked taken but no fill
    disagreement_filled_not_taken = []  # V-4: filled but marked not taken

    for cand in candidates:
        ticker = cand["ticker"]
        date = cand["date"]

        # V-4: Read taken field from file (defaults to inferring from fills if missing)
        taken_from_file = cand.get("taken")
        filled = (ticker, date) in filled_symbols

        # V-4: Cross-check taken field against fills
        if taken_from_file is not None:
            # File has taken field - check for disagreement
            if taken_from_file and not filled:
                disagreement_taken_not_filled.append(cand)
            elif not taken_from_file and filled:
                disagreement_filled_not_taken.append(cand)

        # Classify by actual fill status (for backward compatibility)
        if filled:
            taken_candidates.append(cand)
        else:
            not_taken_candidates.append(cand)

    # Compute forward returns for each candidate
    # Forward return = (price at hold horizon - entry price) / entry price
    # Hold horizon comes from strategy (e.g., willr_oversold = 5 sessions)

    HOLD_HORIZONS = {
        "willr_oversold": 5,  # 5 trading sessions
    }

    taken_returns = []
    not_taken_returns = []
    all_returns_with_rank = []  # (rank, forward_return) for correlation
    missing_bars_count = 0

    for cand in candidates:
        ticker = cand["ticker"]
        date = cand["date"]  # Scan session date (for matching fills)
        # YAML parses dates as datetime.date objects, convert to YYYY-MM-DD string
        from datetime import date as date_type
        if isinstance(date, date_type):
            date = date.strftime("%Y-%m-%d")

        # U-7: signal_bar_date is the date of the completed bar we scored on
        # Used for finding the entry bar in forward return calculation
        signal_bar_date = cand.get("signal_bar_date", date)  # Fallback to date for old candidates
        if isinstance(signal_bar_date, date_type):
            signal_bar_date = signal_bar_date.strftime("%Y-%m-%d")
        entry_price = cand["entry_price_ref"]
        strategy = cand["strategy"]
        rank = cand["rank"]

        horizon = HOLD_HORIZONS.get(strategy)
        if horizon is None:
            # Unknown strategy - skip
            continue

        # Fetch forward bars (from entry date + horizon sessions)
        # We need horizon trading sessions forward from entry date
        try:
            forward_bars_df = bars.get_daily_bars(ticker, lookback_days=horizon + 30)
            if forward_bars_df is None or forward_bars_df.empty:
                missing_bars_count += 1
                continue

            # Convert DataFrame to list of dicts for easier processing
            # DataFrame has Date index, columns: Open, High, Low, Close, Volume
            forward_bars = []
            for bar_date, row in forward_bars_df.iterrows():
                forward_bars.append({
                    "timestamp": bar_date.strftime("%Y-%m-%d"),
                    "close": row["Close"]
                })

            # U-7: Find the bar at signal_bar_date (not scan date)
            # signal_bar_date is the completed bar we scored on
            entry_bar_idx = None
            for idx, bar in enumerate(forward_bars):
                if bar["timestamp"] == signal_bar_date:  # YYYY-MM-DD
                    entry_bar_idx = idx
                    break

            if entry_bar_idx is None:
                # Entry date not in bars - missing data
                missing_bars_count += 1
                continue

            # Find the bar at horizon sessions forward
            exit_bar_idx = entry_bar_idx + horizon
            if exit_bar_idx >= len(forward_bars):
                # Not enough forward bars
                missing_bars_count += 1
                continue

            exit_price = forward_bars[exit_bar_idx]["close"]
            forward_return = (exit_price - entry_price) / entry_price

            # Classify by taken vs not-taken
            if (ticker, date) in filled_symbols:
                taken_returns.append(forward_return)
            else:
                not_taken_returns.append(forward_return)

            # Add to correlation dataset
            all_returns_with_rank.append((rank, forward_return))

        except Exception:
            # Bar fetch failed - count as missing
            missing_bars_count += 1
            continue

    # Compute Spearman rank correlation
    if len(all_returns_with_rank) >= 2:
        ranks = [r[0] for r in all_returns_with_rank]
        returns = [r[1] for r in all_returns_with_rank]
        correlation, p_value = spearmanr(ranks, returns)
        correlation_n = len(all_returns_with_rank)
    else:
        correlation = None
        p_value = None
        correlation_n = 0

    return {
        "taken_returns": taken_returns,
        "not_taken_returns": not_taken_returns,
        "rank_correlation": correlation,
        "correlation_n": correlation_n,
        "correlation_p": p_value,
        "missing_bars_count": missing_bars_count,
        "total_candidates": len(candidates),
        # V-4: Disagreement counts (taken field vs Alpaca fills)
        "disagreement_taken_not_filled": len(disagreement_taken_not_filled),
        "disagreement_filled_not_taken": len(disagreement_filled_not_taken),
    }


def _parse_frontmatter(filepath: Path) -> Optional[Dict]:
    """Parse frontmatter from a candidate markdown file.

    Returns None if parsing fails.
    """
    try:
        content = filepath.read_text()

        # Extract frontmatter between --- delimiters
        if not content.startswith("---"):
            return None

        end_idx = content.find("---", 3)
        if end_idx == -1:
            return None

        frontmatter_str = content[3:end_idx].strip()
        frontmatter = yaml.safe_load(frontmatter_str)

        return frontmatter
    except Exception:
        return None


def print_opportunity_report(result: Dict) -> None:
    """Print opportunity analytics in human-readable format."""
    print(f"\n=== Opportunity Analytics ===\n")

    total = result["total_candidates"]
    print(f"Total candidates: {total}")

    # V-4: Disagreement counts
    disagreement_tnf = result.get("disagreement_taken_not_filled", 0)
    disagreement_fnt = result.get("disagreement_filled_not_taken", 0)

    if disagreement_tnf > 0 or disagreement_fnt > 0:
        print(f"\n** DISAGREEMENTS (taken field vs Alpaca fills) **")
        if disagreement_tnf > 0:
            print(f"  - Candidates marked taken but not filled: {disagreement_tnf}")
        if disagreement_fnt > 0:
            print(f"  - Candidates filled but not marked taken: {disagreement_fnt}")

    # Taken vs not-taken forward returns
    taken = result["taken_returns"]
    not_taken = result["not_taken_returns"]

    if taken:
        taken_mean = sum(taken) / len(taken) * 100  # As percentage
        print(f"\nTaken: {len(taken)} candidates, mean forward return: {taken_mean:+.2f}%")
    else:
        print(f"\nTaken: 0 candidates (denominator: 0)")

    if not_taken:
        not_taken_mean = sum(not_taken) / len(not_taken) * 100
        print(f"Not taken: {len(not_taken)} candidates, mean forward return: {not_taken_mean:+.2f}%")
    else:
        print(f"Not taken: 0 candidates (denominator: 0)")

    # Spearman rank correlation
    corr = result["rank_correlation"]
    corr_n = result["correlation_n"]
    p_val = result["correlation_p"]

    if corr is not None:
        print(f"\nRank correlation: {corr:.3f} (n={corr_n}, p={p_val:.4f})")
    else:
        print(f"\nRank correlation: insufficient data (n={corr_n})")

    # Missing bars
    missing = result["missing_bars_count"]
    print(f"\nMissing forward bars: {missing} (denominator: {total})")
    print()
