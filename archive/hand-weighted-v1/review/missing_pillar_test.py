"""Missing-pillar sensitivity: renormalise (current) vs score a missing pillar as neutral (50).

    uv run python review/missing_pillar_test.py

Offline: reads output/, rescores in memory, writes nothing, never touches the warehouse.
Question (developer, phase 2): version A of the funded cap was rejected because renormalisation
rewarded missing data; does the same effect move the shortlist for markets missing a pillar?
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import pandas as pd  # noqa: E402

from pipeline import scoring  # noqa: E402
from pipeline.score import load_inputs  # noqa: E402

NEUTRAL = 50.0
TOP_N = 15
RENORMALISE = scoring.weighted_total


def neutral_total(pillars: pd.DataFrame, weights: dict[str, float]) -> pd.DataFrame:
    """Same as scoring.weighted_total, but a missing pillar counts as a 50th-percentile score."""
    original = RENORMALISE(pillars, weights)
    active = [pillar for pillar, weight in weights.items() if weight > 0]
    weight_vector = pd.Series({pillar: weights[pillar] for pillar in active})
    scores = pillars[active]
    has_any = scores.notna().any(axis=1)
    total = (scores.fillna(NEUTRAL).mul(weight_vector, axis=1).sum(axis=1) / weight_vector.sum())
    return pd.DataFrame({"total": total.where(has_any),
                         "missing_pillars": original["missing_pillars"]}, index=pillars.index)


def top(result: scoring.ScoringResult) -> pd.DataFrame:
    ranked = result.scored[result.scored["status"] == "qualified"].sort_values("rank")
    return ranked.head(TOP_N)[["rank", "market_name", "total", "missing_pillars"]]


def main() -> int:
    inputs = load_inputs(REPO / "output")
    base = top(scoring.score_markets(inputs.markets, inputs.signals))
    scoring.weighted_total = neutral_total
    try:
        neutral = top(scoring.score_markets(inputs.markets, inputs.signals))
    finally:
        scoring.weighted_total = RENORMALISE
    missing = base[base["missing_pillars"].fillna("").astype(bool)]
    print(f"top {TOP_N} with a missing pillar: {len(missing)}")
    print(missing.to_string(index=False))
    before, after = list(base["market_name"]), list(neutral["market_name"])
    print(f"\noverlap {len(set(before) & set(after))}/{TOP_N}")
    print("in: ", [name for name in after if name not in before])
    print("out:", [name for name in before if name not in after])
    print("\nneutral ranking:")
    for rank, row in enumerate(neutral.itertuples(index=False), start=1):
        was = before.index(row.market_name) + 1 if row.market_name in before else None
        note = "new" if was is None else ("" if was == rank else f"was {was}")
        print(f"{rank:>2} {row.market_name:<48} {row.total:6.2f} {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
