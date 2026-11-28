"""Partner outputs: shortlist, watchlist and robustness tables, and report.md."""

from dataclasses import dataclass, field

import pandas as pd

from pipeline import config
from pipeline.registry import COMPLACENCY_SIGNALS, FRAGMENTATION_SIGNAL, PILLARS
from pipeline.report_phrases import (
    PILLAR_LABELS,
    PILLAR_RISKS,
    describe_signal,
    ordinal,
)
from pipeline.scoring import ScoringResult

ANNOTATION_SIGNALS: tuple[str, ...] = (
    "A_greenfield_switch_share", "A_switch_to_young_share", "T3_young_churn",
    "L2_same_space_leader_share",
)
# Scored, but never quoted as a reason: a raw acquirer count grows with the parent's size
# (the AI parent has ~17k vendors and a 3.7% exit rate), so "379 acquirers" would mislead.
# Leadership signals are annotations since the phase-2 review (weight 0), so never a reason either.
NOT_A_REASON: tuple[str, ...] = (
    "X3_distinct_acquirers", "L1_prior_exit_share", "L2_same_space_leader_share",
)
WHO_TO_CALL_LIMIT = 5
# Naming a "risk" for a pillar in the top 40% would mislead; say it is not weak instead.
STRONG_PILLAR_FLOOR = 60


@dataclass(frozen=True)
class ReportInputs:
    result: ScoringResult
    foundation_funnel: pd.DataFrame | None = None
    vendors: pd.DataFrame | None = None
    run_meta: dict[str, object] = field(default_factory=dict)
    missing_pillar_files: tuple[str, ...] = ()
    weights: dict[str, float] = field(default_factory=lambda: dict(config.WEIGHTS))
    campaign: pd.DataFrame | None = None


def _value(result: ScoringResult, market_id: str, signal_id: str) -> float:
    values = result.values
    if market_id not in values.index or signal_id not in values.columns:
        return float("nan")
    return float(values.at[market_id, signal_id])


def top_signals(result: ScoringResult, market_id: str, count: int) -> list[tuple[str, float]]:
    """The market's highest-percentile scored signals as (signal_id, percentile)."""
    if market_id not in result.percentiles.index:
        return []
    row = result.percentiles.loc[market_id].drop(labels=list(NOT_A_REASON), errors="ignore")
    return list(row.dropna().sort_values(ascending=False).head(count).items())


def why_now_lines(result: ScoringResult, market_id: str, count: int = 3) -> list[str]:
    return [
        f"{describe_signal(signal_id, _value(result, market_id, signal_id))} "
        f"({ordinal(rank)} percentile)"
        for signal_id, rank in top_signals(result, market_id, count)
    ]


def one_line_reason(result: ScoringResult, market_id: str) -> str:
    best = top_signals(result, market_id, 1)
    if not best:
        return "no scored signals"
    signal_id = best[0][0]
    return describe_signal(signal_id, _value(result, market_id, signal_id))


def whitespace_line(result: ScoringResult, market: pd.Series) -> str:
    market_id = market["market_id"]
    path = market["whitespace_path"]
    if path == "fragmentation":
        top3 = describe_signal(FRAGMENTATION_SIGNAL, _value(result, market_id, FRAGMENTATION_SIGNAL))
        return f"Fragmented market. {top3}."
    if path == "complacency":
        details = [
            describe_signal(signal_id, value)
            for signal_id in COMPLACENCY_SIGNALS
            if pd.notna(value := _value(result, market_id, signal_id))
        ]
        return "Complacent incumbents. " + "; ".join(details) + "."
    return "No whitespace signal available."


def main_risk_line(market: pd.Series) -> str:
    scores = {pillar: market[pillar] for pillar in PILLARS
              if pd.notna(market[pillar]) and config.WEIGHTS.get(pillar, 0) > 0}
    if not scores:
        return "No pillar scores available."
    weakest = min(scores, key=lambda pillar: scores[pillar])
    if scores[weakest] >= STRONG_PILLAR_FLOOR:
        return (f"No pillar below {STRONG_PILLAR_FLOOR}; the softest is "
                f"{PILLAR_LABELS[weakest]} ({scores[weakest]:.0f}/100).")
    return f"{PILLAR_LABELS[weakest]} ({scores[weakest]:.0f}/100): {PILLAR_RISKS[weakest]}."


def who_to_call_lines(vendors: pd.DataFrame | None, market_id: str) -> list[str]:
    if vendors is None or vendors.empty:
        return ["No young-vendor detail in this run."]
    rows = vendors[vendors["market_id"] == market_id].copy()
    if rows.empty:
        return ["No young vendors matched in this market."]
    rows["headcount_added_365d"] = pd.to_numeric(rows["headcount_added_365d"], errors="coerce")
    rows = rows.sort_values("headcount_added_365d", ascending=False).head(WHO_TO_CALL_LIMIT)
    lines = []
    for _, vendor in rows.iterrows():
        stage = vendor["stage"] if pd.notna(vendor["stage"]) else "stage unknown"
        funded = vendor["last_funding_date"] if pd.notna(vendor["last_funding_date"]) else "unknown"
        added = vendor["headcount_added_365d"]
        added_text = f"{added:+.0f} people in 12 months" if pd.notna(added) else "hiring unknown"
        headcount = pd.to_numeric(vendor["headcount"], errors="coerce")
        size_text = f", now {headcount:.0f}" if pd.notna(headcount) else ""
        lines.append(f"{vendor['vendor_name']} ({vendor['domain']}): {stage}, "
                     f"last funded {funded}, {added_text}{size_text}"
                     f"{match_check_note(stage, headcount)}")
    return lines


def match_check_note(stage: str, headcount: float) -> str:
    """Flag a vendor whose size contradicts its stage: the domain may map to another company."""
    early = str(stage).lower() in config.MATCH_CHECK_EARLY_STAGES
    if early and pd.notna(headcount) and headcount >= config.MATCH_CHECK_MIN_HEADCOUNT:
        return (" [check the match: stage and headcount disagree, so this domain may belong to "
                "a different company]")
    return ""


def annotation_lines(result: ScoringResult, market: pd.Series) -> list[str]:
    market_id = market["market_id"]
    lines = [
        describe_signal(signal_id, value)
        for signal_id in ANNOTATION_SIGNALS
        if pd.notna(value := _value(result, market_id, signal_id))
    ]
    if isinstance(market["missing_pillars"], str) and market["missing_pillars"]:
        missing = ", ".join(PILLAR_LABELS[p] for p in market["missing_pillars"].split(";"))
        lines.append(f"No data for: {missing} (score uses the remaining weights)")
    if market["low_confidence"]:
        lines.append(f"Low confidence: only {market['coverage']:.0%} of products matched a company")
    return lines


def qualified_ranked(result: ScoringResult) -> pd.DataFrame:
    scored = result.scored
    return scored[scored["status"] == "qualified"].sort_values("rank")


def cutoff_total(result: ScoringResult) -> float:
    """Score of the last market on the shortlist (#15)."""
    ranked = qualified_ranked(result)
    size = config.SHORTLIST_DEPTH + config.SHORTLIST_NEXT
    return float(ranked["total"].iloc[min(size, len(ranked)) - 1]) if len(ranked) else float("nan")


def band(total: float, cutoff: float) -> str:
    # Ranks 12-16 sat within ~1 point and swapped under 30 sensitivity variants
    # (output/review/methodology.md), so a market that close to the cut is not "in" or "out".
    return "bubble" if abs(total - cutoff) <= config.BUBBLE_POINTS else "core"


def bubble_challengers(result: ScoringResult) -> pd.DataFrame:
    """Markets just below the shortlist cut but within BUBBLE_POINTS of it."""
    ranked = qualified_ranked(result)
    size = config.SHORTLIST_DEPTH + config.SHORTLIST_NEXT
    below = ranked.iloc[size:]
    return below[below["total"] >= cutoff_total(result) - config.BUBBLE_POINTS]


def shortlist_table(result: ScoringResult) -> pd.DataFrame:
    depth, following = config.SHORTLIST_DEPTH, config.SHORTLIST_NEXT
    top = qualified_ranked(result).head(depth + following).copy()
    top["tier"] = ["depth"] * min(depth, len(top)) + ["next"] * max(len(top) - depth, 0)
    cutoff = cutoff_total(result)
    top["band"] = [band(total, cutoff) for total in top["total"]]
    top["why_now"] = [one_line_reason(result, market_id) for market_id in top["market_id"]]
    columns = ["rank", "tier", "band", "market_id", "market_name", "parent_name", "total", *PILLARS,
               "whitespace_path", "robust", "mostly_robust", "low_confidence", "missing_pillars",
               "why_now"]
    return top[columns].reset_index(drop=True)


WHY_LISTED = {
    "watchlist": "below the size gates, growing fast",
    "too_new": "passes every gate, prior-window base too small to measure growth",
}


def watchlist_table(result: ScoringResult) -> pd.DataFrame:
    watch = result.scored[result.scored["status"].isin(list(WHY_LISTED))].copy()
    watch["why_listed"] = watch["status"].map(WHY_LISTED)
    watch["review_growth_rel"] = [
        _value(result, market_id, "P1_review_growth_rel") for market_id in watch["market_id"]
    ]
    columns = ["market_id", "market_name", "parent_name", "why_listed", "n_products_last24",
               "n_reviews_last24", "review_growth_rel", "failed_gates"]
    ordered = watch.sort_values(["status", "review_growth_rel"], ascending=[False, False],
                                na_position="last")
    return ordered[columns].reset_index(drop=True)


def robustness_table(result: ScoringResult) -> pd.DataFrame:
    names = result.scored.set_index("market_id")[["market_name"]]
    table = result.robustness.join(names).dropna(subset=["rank_base"]).sort_values("rank_base")
    rank_columns = [column for column in table.columns if column.startswith("rank_")]
    table[rank_columns] = table[rank_columns].astype("Int64")
    return table.reset_index()[["market_id", "market_name", *rank_columns, "robust", "mostly_robust"]]
