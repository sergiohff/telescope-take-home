"""CLI: score every market and write the partner outputs.

    uv run python -m pipeline.score
    PIPELINE_OUTPUT_DIR=tests/fixtures uv run python -m pipeline.score
"""

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from pipeline import config
from pipeline.registry import OWNERS
from pipeline.report import ReportInputs, robustness_table, shortlist_table, watchlist_table
from pipeline.report_markdown import render_report
from pipeline.scoring import ScoringResult, score_markets

VENDOR_FILE = "company_vendors.csv"
ID_COLUMNS = {"market_id": str, "parent_id": str, "signal_id": str}


def output_root() -> Path:
    return Path(os.environ.get("PIPELINE_OUTPUT_DIR", "output"))


@dataclass(frozen=True)
class PipelineInputs:
    markets: pd.DataFrame
    signals: pd.DataFrame
    foundation_funnel: pd.DataFrame | None
    vendors: pd.DataFrame | None
    run_meta: dict[str, object]
    missing_pillar_files: tuple[str, ...]
    campaign: pd.DataFrame | None = None


def _read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=ID_COLUMNS, keep_default_na=True)


def signal_files(signals_dir: Path) -> list[Path]:
    """Pillar signal files; vendor detail files share the folder but are not signals."""
    return sorted(
        path for path in signals_dir.glob("*.csv") if not path.stem.endswith("_vendors")
    )


def load_signals(signals_dir: Path) -> tuple[pd.DataFrame, tuple[str, ...]]:
    frames = []
    for path in signal_files(signals_dir):
        frame = _read_csv(path)
        frame["source_file"] = path.stem
        frames.append(frame)
    found = {path.stem for path in signal_files(signals_dir)}
    missing = tuple(owner for owner in OWNERS if owner not in found)
    if not frames:
        empty = pd.DataFrame(columns=["market_id", "signal_id", "value", "n_basis", "note"])
        return empty, missing
    return pd.concat(frames, ignore_index=True), missing


def load_inputs(root: Path | None = None) -> PipelineInputs:
    base = output_root() if root is None else Path(root)
    markets = _read_csv(base / "foundation" / "markets.csv")
    funnel_path = base / "foundation" / "funnel.csv"
    vendors_path = base / "signals" / VENDOR_FILE
    meta_path = base / "run_meta.json"
    campaign_path = base / "checks" / "campaign_exposure.csv"
    signals, missing = load_signals(base / "signals")
    return PipelineInputs(
        markets=markets,
        signals=signals,
        foundation_funnel=_read_csv(funnel_path) if funnel_path.exists() else None,
        vendors=_read_csv(vendors_path) if vendors_path.exists() else None,
        run_meta=json.loads(meta_path.read_text()) if meta_path.exists() else {},
        missing_pillar_files=missing,
        campaign=_read_csv(campaign_path) if campaign_path.exists() else None,
    )


def report_inputs(inputs: PipelineInputs, result: ScoringResult,
                  weights: dict[str, float]) -> ReportInputs:
    return ReportInputs(result=result, foundation_funnel=inputs.foundation_funnel,
                        vendors=inputs.vendors, run_meta=inputs.run_meta,
                        missing_pillar_files=inputs.missing_pillar_files, weights=weights,
                        campaign=inputs.campaign)


def write_outputs(base: Path, report: ReportInputs) -> list[Path]:
    result = report.result
    outputs = {
        base / "scored_markets.csv": result.scored,
        base / "shortlist.csv": shortlist_table(result),
        base / "watchlist.csv": watchlist_table(result),
        base / "robustness.csv": robustness_table(result),
    }
    for path, frame in outputs.items():
        frame.to_csv(path, index=False, float_format="%.4f")
    report_path = base / "report.md"
    report_path.write_text(render_report(report))
    return [*outputs, report_path]


def run(root: Path | None = None, weights: dict[str, float] | None = None) -> list[Path]:
    base = output_root() if root is None else Path(root)
    active_weights = dict(config.WEIGHTS if weights is None else weights)
    inputs = load_inputs(base)
    result = score_markets(inputs.markets, inputs.signals, active_weights)
    return write_outputs(base, report_inputs(inputs, result, active_weights))


GATE_COLUMNS: tuple[str, ...] = (
    "market_id", "market_name", "parent_name", "excluded_reason", "n_products_last24",
    "n_reviews_last24", "coverage", "gate_G1", "gate_G2", "gate_G3", "gate_G4",
)


def run_gates(root: Path | None = None) -> list[Path]:
    """Write only the scope-gate outcomes; the ranking comes from review/model_ranking.py."""
    base = output_root() if root is None else Path(root)
    inputs = load_inputs(base)
    result = score_markets(inputs.markets, inputs.signals, dict(config.WEIGHTS))
    gates_path = base / "foundation" / "gates.csv"
    result.scored[list(GATE_COLUMNS)].to_csv(gates_path, index=False, float_format="%.4f")
    return [gates_path]


def main() -> int:
    for path in run():
        print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
