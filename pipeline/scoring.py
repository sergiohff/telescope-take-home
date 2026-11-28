"""Pure scoring functions: gates, percentiles, pillar scores, totals and robustness.

Every rule mirrors contracts/definitions.md. Thresholds and weights come from
pipeline/config.py so a partner can change them in one place.
"""

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd

from pipeline import config
from pipeline.registry import (
    COMPLACENCY_SIGNALS,
    FRAGMENTATION_SIGNAL,
    PILLARS,
    Direction,
    scored_signals,
)

GateId = Literal["G1", "G2", "G3", "G4", "G5"]
MarketStatus = Literal["excluded", "qualified", "too_new", "watchlist", "gated"]
WhitespacePath = Literal["fragmentation", "complacency"]
GateOutcome = Literal["pass", "fail", "skip"]

GATE_IDS: tuple[GateId, ...] = ("G1", "G2", "G3", "G4", "G5")
ID_SEPARATOR = ";"


@dataclass(frozen=True)
class ScoringResult:
    scored: pd.DataFrame
    percentiles: pd.DataFrame
    robustness: pd.DataFrame
    gate_funnel: pd.DataFrame
    values: pd.DataFrame


def wide_values(signals: pd.DataFrame) -> pd.DataFrame:
    """Long signal rows -> one row per market, one float column per signal_id."""
    if signals.empty:
        return pd.DataFrame(dtype=float)
    numeric = signals.assign(value=pd.to_numeric(signals["value"], errors="coerce"))
    wide = numeric.pivot_table(
        index="market_id", columns="signal_id", values="value", aggfunc="first", dropna=False
    )
    wide.columns.name = None
    return wide.astype(float)


def _signal_value(values: pd.DataFrame, market_id: str, signal_id: str) -> float:
    if signal_id not in values.columns or market_id not in values.index:
        return float("nan")
    return float(values.at[market_id, signal_id])


def _gate_outcomes(market: pd.Series, values: pd.DataFrame) -> dict[GateId, GateOutcome]:
    market_id = market["market_id"]
    coverage = float(market["coverage"]) if pd.notna(market["coverage"]) else float("nan")
    # Vendor-share gates rest on matched vendors; with thin coverage they would judge a
    # market by a biased sample, so the contract skips them instead.
    vendor_gates_apply = coverage >= config.GATE_MIN_COVERAGE_FOR_VENDOR_GATES
    outcomes: dict[GateId, GateOutcome] = {}

    products = market["n_products_last24"]
    outcomes["G1"] = "pass" if pd.notna(products) and products >= config.GATE_MIN_PRODUCTS else "fail"
    reviews = market["n_reviews_last24"]
    outcomes["G2"] = (
        "pass" if pd.notna(reviews) and reviews >= config.GATE_MIN_REVIEWS_LAST24 else "fail"
    )

    solo = _signal_value(values, market_id, "G3_solo_share")
    b2b = _signal_value(values, market_id, "G3_b2b_vendor_share")
    g3_parts: list[bool] = []
    if not np.isnan(solo):
        g3_parts.append(solo <= config.GATE_MAX_SOLO_SHARE)
    if vendor_gates_apply and not np.isnan(b2b):
        g3_parts.append(b2b >= config.GATE_MIN_B2B_VENDOR_SHARE)
    outcomes["G3"] = "skip" if not g3_parts else ("pass" if all(g3_parts) else "fail")

    software = _signal_value(values, market_id, "G4_software_vendor_share")
    if not vendor_gates_apply or np.isnan(software):
        outcomes["G4"] = "skip"
    else:
        outcomes["G4"] = "pass" if software >= config.GATE_MIN_SOFTWARE_VENDOR_SHARE else "fail"

    pull = _signal_value(values, market_id, "P1_review_growth_rel")
    if np.isnan(pull):
        outcomes["G5"] = "skip"
    else:
        outcomes["G5"] = "pass" if pull >= config.GATE_MIN_PULL else "fail"
    return outcomes


def _is_watchlist(market: pd.Series, failed: list[GateId], pull: float) -> bool:
    # "Failing only G2" is read as: G2 failed and nothing beyond the size gates failed.
    # The ">= 5 products" clause only bites if a G1 failure (< 10 products) is tolerated.
    size_only = "G2" in failed and set(failed) <= {"G1", "G2"}
    products = market["n_products_last24"]
    return (
        size_only
        and not np.isnan(pull)
        and pull >= config.WATCHLIST_MIN_PULL
        and pd.notna(products)
        and products >= config.WATCHLIST_MIN_PRODUCTS
    )


def apply_gates(markets: pd.DataFrame, values: pd.DataFrame) -> pd.DataFrame:
    """Status, failing gate ids and skipped gate ids for every market."""
    rows: list[dict[str, object]] = []
    for _, market in markets.iterrows():
        excluded_reason = market.get("excluded_reason")
        if isinstance(excluded_reason, str) and excluded_reason.strip():
            rows.append({"market_id": market["market_id"], "status": "excluded",
                         "failed_gates": "", "skipped_gates": "",
                         **{f"gate_{gate}": "" for gate in GATE_IDS}})
            continue
        outcomes = _gate_outcomes(market, values)
        failed = [gate for gate in GATE_IDS if outcomes[gate] == "fail"]
        skipped = [gate for gate in GATE_IDS if outcomes[gate] == "skip"]
        pull = _signal_value(values, market["market_id"], "P1_review_growth_rel")
        status: MarketStatus
        if not failed:
            # Passing every gate but with no measurable pull (prior base < 10) is listed, not ranked:
            # growth cannot be compared yet (prep/market-design.md section 6).
            status = "too_new" if "G5" in skipped else "qualified"
        elif _is_watchlist(market, failed, pull):
            status = "watchlist"
        else:
            status = "gated"
        rows.append({"market_id": market["market_id"], "status": status,
                     "failed_gates": ID_SEPARATOR.join(failed),
                     "skipped_gates": ID_SEPARATOR.join(skipped),
                     **{f"gate_{gate}": outcomes[gate] for gate in GATE_IDS}})
    return pd.DataFrame(rows)


def gate_funnel(gates: pd.DataFrame) -> pd.DataFrame:
    """Markets left after each gate, applied in contract order."""
    remaining = gates[gates["status"] != "excluded"]
    steps = [{"step": "not excluded", "markets_remaining": len(remaining)}]
    for gate in GATE_IDS:
        remaining = remaining[remaining[f"gate_{gate}"] != "fail"]
        steps.append({"step": f"after {gate}", "markets_remaining": len(remaining)})
    ranked = remaining[remaining["status"] == "qualified"]
    steps.append({"step": "ranked (too new to rank removed)", "markets_remaining": len(ranked)})
    return pd.DataFrame(steps)


def percentile(values: pd.Series, direction: Direction) -> pd.Series:
    """0-100 percentile of non-null values; nulls stay null.

    The midpoint form (rank - 0.5) / n keeps the mean at exactly 50, so pillars built
    from different signal counts stay on one scale.
    """
    oriented = values if direction == "+" else -values
    count = int(oriented.notna().sum())
    if count == 0:
        return pd.Series(np.nan, index=values.index)
    return (oriented.rank(method="average") - 0.5) / count * 100


def signal_percentiles(values: pd.DataFrame, qualified_ids: list[str]) -> pd.DataFrame:
    """Percentile of every score-kind signal among qualified markets."""
    qualified = values.reindex(index=qualified_ids)
    columns: dict[str, pd.Series] = {}
    for signal in scored_signals():
        raw = qualified[signal.signal_id] if signal.signal_id in qualified.columns else (
            pd.Series(np.nan, index=qualified.index)
        )
        columns[signal.signal_id] = percentile(raw.astype(float), signal.direction)
    return pd.DataFrame(columns, index=pd.Index(qualified_ids, name="market_id"))


def pillar_scores(percentiles: pd.DataFrame) -> pd.DataFrame:
    """Pillar means, plus whitespace via the better of its two paths, re-ranked."""
    scores = pd.DataFrame(index=percentiles.index)
    for pillar in PILLARS:
        if pillar == "whitespace":
            continue
        signal_ids = [signal.signal_id for signal in scored_signals(pillar)]
        scores[pillar] = percentiles[signal_ids].mean(axis=1, skipna=True)

    fragmentation = percentiles[FRAGMENTATION_SIGNAL]
    complacency = percentiles[list(COMPLACENCY_SIGNALS)].mean(axis=1, skipna=True)
    best = pd.concat([fragmentation, complacency], axis=1).max(axis=1, skipna=True)
    path = pd.Series(pd.NA, index=percentiles.index, dtype="object")
    path[fragmentation.notna() | complacency.notna()] = "fragmentation"
    path[complacency.notna() & (fragmentation.isna() | (complacency > fragmentation))] = (
        "complacency"
    )
    scores["fragmentation"] = fragmentation
    scores["complacency"] = complacency
    scores["whitespace_raw"] = best
    # A max of two percentiles is biased upward; re-ranking puts whitespace back on the
    # same 0-100 scale (mean 50) as every other pillar.
    scores["whitespace"] = percentile(best, "+")
    scores["whitespace_path"] = path
    return scores


def weighted_total(pillars: pd.DataFrame, weights: dict[str, float]) -> pd.DataFrame:
    """Weighted mean over the pillars a market has; weights renormalize per market."""
    active = [pillar for pillar, weight in weights.items() if weight > 0]
    scores = pillars[active]
    weight_vector = pd.Series({pillar: weights[pillar] for pillar in active})
    present = scores.notna()
    used_weight = present.mul(weight_vector, axis=1).sum(axis=1)
    weighted_sum = scores.fillna(0).mul(weight_vector, axis=1).sum(axis=1)
    total = (weighted_sum / used_weight).where(used_weight > 0)
    missing = present.apply(
        lambda row: ID_SEPARATOR.join(pillar for pillar in active if not row[pillar]), axis=1
    )
    return pd.DataFrame({"total": total, "missing_pillars": missing}, index=pillars.index)


def rank_totals(total: pd.Series) -> pd.Series:
    """1 = best; ties broken by market_id so reruns are stable."""
    ordered = total.dropna().sort_index().sort_values(ascending=False, kind="mergesort")
    ranks = pd.Series(np.arange(1, len(ordered) + 1), index=ordered.index, dtype=float)
    return ranks.reindex(total.index)


def weight_variants(weights: dict[str, float]) -> dict[str, dict[str, float]]:
    """Base, equal weights, and each scored (weight > 0) pillar dropped in turn."""
    variants: dict[str, dict[str, float]] = {"base": dict(weights)}
    scored = [pillar for pillar, weight in weights.items() if weight > 0]
    variants["equal"] = {pillar: (1.0 if pillar in scored else 0.0) for pillar in weights}
    for dropped in scored:
        variants[f"drop_{dropped}"] = {
            pillar: (0.0 if pillar == dropped else weight) for pillar, weight in weights.items()
        }
    return variants


def robustness(pillars: pd.DataFrame, weights: dict[str, float], top_n: int) -> pd.DataFrame:
    """Rank under every weight variant; robust = top_n in all, mostly_robust = in all but two."""
    ranks = pd.DataFrame(index=pillars.index)
    for name, variant in weight_variants(weights).items():
        ranks[f"rank_{name}"] = rank_totals(weighted_total(pillars, variant)["total"])
    in_top = ranks <= top_n
    ranks["robust"] = in_top.all(axis=1)
    ranks["mostly_robust"] = in_top.sum(axis=1) >= len(in_top.columns) - 2
    return ranks


def score_markets(
    markets: pd.DataFrame, signals: pd.DataFrame, weights: dict[str, float] | None = None
) -> ScoringResult:
    """Run every scoring step and return one row per market plus the supporting tables."""
    active_weights = dict(config.WEIGHTS if weights is None else weights)
    unknown = set(active_weights) - set(PILLARS)
    if unknown:
        raise ValueError(f"unknown pillars in weights: {sorted(unknown)}")
    values = wide_values(signals)
    gates = apply_gates(markets, values)
    qualified_ids = gates.loc[gates["status"] == "qualified", "market_id"].tolist()
    percentiles = signal_percentiles(values, qualified_ids)
    pillars = pillar_scores(percentiles)
    totals = weighted_total(pillars, active_weights)
    robust = robustness(pillars, active_weights, config.ROBUST_TOP_N)

    scored = markets.merge(gates, on="market_id", how="left")
    per_market = pd.concat([pillars, totals, robust], axis=1)
    per_market["rank"] = per_market["rank_base"]
    keep = [*PILLARS, "fragmentation", "complacency", "whitespace_path",
            "total", "rank", "robust", "mostly_robust", "missing_pillars"]
    scored = scored.merge(per_market[keep], left_on="market_id", right_index=True, how="left")
    scored["robust"] = scored["robust"].fillna(False).astype(bool)
    scored["mostly_robust"] = scored["mostly_robust"].fillna(False).astype(bool)
    scored["rank"] = scored["rank"].astype("Int64")
    coverage = pd.to_numeric(scored["coverage"], errors="coerce").fillna(0)
    scored["low_confidence"] = coverage < config.GATE_MIN_COVERAGE_FOR_VENDOR_GATES
    scored = scored.sort_values(["rank", "market_id"], na_position="last").reset_index(drop=True)
    return ScoringResult(scored=scored, percentiles=percentiles, robustness=robust,
                         gate_funnel=gate_funnel(gates), values=values)
