import filecmp
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pipeline import config
from pipeline.registry import SIGNALS, scored_signals
from pipeline.score import PipelineInputs
from pipeline.scoring import (
    ScoringResult,
    percentile,
    pillar_scores,
    score_markets,
    weighted_total,
)
from tests.make_fixtures import FIXTURE_ROOT


def _market(result: ScoringResult, market_id: str) -> pd.Series:
    return result.scored.set_index("market_id").loc[market_id]


@pytest.mark.parametrize(
    ("market_id", "status", "failed"),
    [
        ("1005", "gated", "G1"),
        ("1006", "gated", "G2"),
        ("1009", "gated", "G3"),
        ("1010", "gated", "G3"),
        ("1012", "gated", "G4"),
        ("1013", "gated", "G5"),
        ("1007", "watchlist", "G2"),
        ("1008", "watchlist", "G1;G2"),
        ("1011", "qualified", ""),
        ("1014", "qualified", ""),
    ],
)
def test_each_gate_case(result: ScoringResult, market_id: str, status: str, failed: str) -> None:
    market = _market(result, market_id)
    assert market["status"] == status
    assert (market["failed_gates"] if isinstance(market["failed_gates"], str) else "") == failed


def test_vendor_gates_skip_on_low_coverage(result: ScoringResult) -> None:
    assert "G4" in _market(result, "1014")["skipped_gates"]
    assert bool(_market(result, "1014")["low_confidence"])
    assert _market(result, "1011")["gate_G3"] == "pass"


def test_excluded_markets_are_not_scored(result: ScoringResult) -> None:
    excluded = result.scored[result.scored["status"] == "excluded"]
    assert len(excluded) == 6
    assert excluded["rank"].isna().all()


def test_gated_and_watchlist_markets_have_no_rank(result: ScoringResult) -> None:
    unranked = result.scored[result.scored["status"] != "qualified"]
    assert unranked["rank"].isna().all()


def test_gate_funnel_is_monotonic(result: ScoringResult) -> None:
    counts = result.gate_funnel["markets_remaining"].tolist()
    assert counts == sorted(counts, reverse=True)
    assert counts[-1] == int((result.scored["status"] == "qualified").sum())


def test_whitespace_paths(result: ScoringResult) -> None:
    assert _market(result, "1002")["whitespace_path"] == "complacency"
    assert _market(result, "1003")["whitespace_path"] == "fragmentation"


def test_whitespace_rerank_removes_max_inflation(result: ScoringResult) -> None:
    pillars = pillar_scores(result.percentiles)
    raw_max = pillars["whitespace_raw"].dropna()
    assert raw_max.mean() > 55
    assert pillars["whitespace"].dropna().mean() == pytest.approx(50, abs=0.5)


def test_missing_pillar_renormalizes_weights(result: ScoringResult) -> None:
    market = _market(result, "1004")
    assert market["missing_pillars"] == "exit"
    assert pd.isna(market["exit"])
    present = {p: w for p, w in config.WEIGHTS.items() if p != "exit"}
    expected = sum(market[p] * w for p, w in present.items()) / sum(present.values())
    assert market["total"] == pytest.approx(expected)


def test_robust_flag(result: ScoringResult) -> None:
    top = _market(result, "1001")
    assert top["rank"] == 1
    assert bool(top["robust"])
    rank_columns = [c for c in result.robustness.columns if c.startswith("rank_")]
    assert len(rank_columns) == 2 + sum(weight > 0 for weight in config.WEIGHTS.values())
    flagged = result.robustness["robust"]
    in_every_top = (result.robustness[rank_columns] <= config.ROBUST_TOP_N).all(axis=1)
    assert flagged.equals(in_every_top)
    assert 0 < flagged.sum() <= config.ROBUST_TOP_N


def test_percentile_direction_and_nulls() -> None:
    values = pd.Series([1.0, 2.0, np.nan, 3.0, 4.0])
    higher = percentile(values, "+")
    lower = percentile(values, "-")
    assert higher.iloc[3] > higher.iloc[0]
    assert lower.iloc[0] > lower.iloc[3]
    assert np.isnan(higher.iloc[2])
    assert higher.dropna().mean() == pytest.approx(50)


def test_only_score_signals_are_ranked(result: ScoringResult) -> None:
    ranked = set(result.percentiles.columns)
    assert ranked == {signal.signal_id for signal in scored_signals()}
    unranked = {signal.signal_id for signal in SIGNALS if signal.kind != "score"}
    assert not ranked & unranked


def test_percentiles_only_cover_qualified(result: ScoringResult) -> None:
    qualified = set(result.scored.loc[result.scored["status"] == "qualified", "market_id"])
    assert set(result.percentiles.index) == qualified


def test_weighted_total_skips_zero_weights() -> None:
    pillars = pd.DataFrame({"pull": [80.0, np.nan], "exit": [20.0, 40.0]}, index=["a", "b"])
    totals = weighted_total(pillars, {"pull": 0.5, "exit": 0.0})
    assert totals.loc["a", "total"] == pytest.approx(80)
    assert np.isnan(totals.loc["b", "total"])
    assert totals.loc["b", "missing_pillars"] == "pull"


def test_custom_weights_change_ranks(inputs: PipelineInputs) -> None:
    only_exit = {pillar: 0.0 for pillar in config.WEIGHTS} | {"exit": 1.0}
    rescored = score_markets(inputs.markets, inputs.signals, only_exit)
    best = rescored.scored.dropna(subset=["rank"]).iloc[0]
    assert best["exit"] == rescored.scored["exit"].max()


def test_unknown_weight_pillar_is_rejected(inputs: PipelineInputs) -> None:
    with pytest.raises(ValueError, match="unknown pillars"):
        score_markets(inputs.markets, inputs.signals, {"vibes": 1.0})


def test_committed_fixtures_match_generator(fixture_root: Path) -> None:
    for relative in ("foundation/markets.csv", "signals/demand.csv", "signals/company.csv",
                     "signals/capital.csv", "signals/revelio.csv",
                     "signals/company_vendors.csv"):
        assert filecmp.cmp(FIXTURE_ROOT / relative, fixture_root / relative, shallow=False), relative
