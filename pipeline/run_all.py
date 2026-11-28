"""Reproduce every output from the SQL files: the one command a reviewer runs.

    uv run python -m pipeline.run_all                  # foundation, every pillar, scoring
    uv run python -m pipeline.run_all --pillar demand  # rebuild one pillar's signal file
    uv run python -m pipeline.run_all --score-only     # re-score existing outputs

Conventions (contracts/layout.md):
- sql/foundation/markets.sql -> <out>/foundation/markets.csv
- every sql/signals/<pillar>/*.sql returns long-format rows; they are concatenated into
  <out>/signals/<pillar>.csv. A file named vendors.sql goes to <out>/signals/<pillar>_vendors.csv.
- If the demand folder is still empty, the G2-only safety net (v0_demand_core.sql) stands in.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import pandas

from pipeline import config, score
from pipeline.errors import PipelineError
from pipeline.query import run_sql
from pipeline.sql_template import REPO_ROOT, SQL_ROOT

PILLARS: tuple[str, ...] = ("demand", "company", "capital", "revelio")
# Revelio annotates the ranking, so it runs after scoring, on the current top markets.
SCORED_PILLARS: tuple[str, ...] = ("demand", "company", "capital")
LONG_COLUMNS: tuple[str, ...] = ("market_id", "signal_id", "value", "n_basis", "note")
REVELIO_TOP_N = 30
DOMAIN_PATTERN = re.compile(r"^[a-z0-9][a-z0-9.\-]*\.[a-z]{2,}$")


def run_file(sql_path: Path, params: dict[str, str] | None = None) -> pandas.DataFrame:
    """Run one SQL file through the guarded, logged runner."""
    source = sql_path.relative_to(REPO_ROOT).as_posix()
    return run_sql(sql_path.read_text(encoding="utf-8"), source=source, params=params)


def revelio_params(out_root: Path) -> dict[str, str]:
    """'<domain> <market_id>' pairs for young vendors of the top-ranked markets."""
    scored = pandas.read_csv(out_root / "scored_markets.csv")
    top = scored.dropna(subset=["rank"]).sort_values("rank").head(REVELIO_TOP_N)
    vendors = pandas.read_csv(out_root / "signals" / "company_vendors.csv")
    vendors = vendors[vendors["market_id"].isin(top["market_id"])]
    pairs = sorted(
        {
            f"'{domain} {int(market_id)}'"
            for domain, market_id in zip(vendors["domain"], vendors["market_id"], strict=True)
            if isinstance(domain, str) and DOMAIN_PATTERN.match(domain)
        }
    )
    if not pairs:
        raise PipelineError("no young-vendor domains for the top markets; build company first")
    return {"vendor_pairs": ", ".join(pairs)}


def build_foundation(out_root: Path) -> pandas.DataFrame:
    """Market list, the size-gate funnel and run metadata."""
    markets = run_file(SQL_ROOT / "foundation" / "markets.sql")
    foundation_dir = out_root / "foundation"
    foundation_dir.mkdir(parents=True, exist_ok=True)
    markets.to_csv(foundation_dir / "markets.csv", index=False)
    write_funnel(markets, foundation_dir / "funnel.csv")
    write_run_meta(out_root / "run_meta.json")
    return markets


def write_funnel(markets: pandas.DataFrame, path: Path) -> None:
    """Foundation steps only; scoring reports G1 onwards."""
    included = markets[markets["excluded_reason"].isna()]
    steps = [
        ("G2 leaf categories with products", len(markets)),
        ("after excluding Other / Services", len(included)),
    ]
    pandas.DataFrame(steps, columns=["step", "markets_remaining"]).to_csv(path, index=False)


def write_run_meta(path: Path) -> None:
    meta = {
        "attribution_mode": "fractional (1/k per leaf)",
        "recent_window": f"{config.RECENT[0]} to {config.RECENT[1]}",
        "prior_window": f"{config.PRIOR[0]} to {config.PRIOR[1]}",
        "exit_window": f"{config.EXIT_WINDOW[0]} to {config.EXIT_WINDOW[1]}",
        "gate_min_reviews_last24": config.GATE_MIN_REVIEWS_LAST24,
        "growth_min_prior": config.GROWTH_MIN_PRIOR,
        "growth_pseudo_count": config.GROWTH_PSEUDO_COUNT,
        "vendor_solicited_rule": "REVIEW_SOURCE LIKE 'invitation from a seller%' OR '%on behalf of seller%'",
        "revelio_top_n": REVELIO_TOP_N,
    }
    path.write_text(json.dumps(meta, indent=2), encoding="utf-8")


def build_checks(out_root: Path) -> list[Path]:
    """Robustness checks (sql/checks/*.sql): reported next to the ranking, never scored."""
    checks_dir = out_root / "checks"
    checks_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for sql_path in sorted((SQL_ROOT / "checks").glob("*.sql")):
        path = checks_dir / f"{sql_path.stem}.csv"
        run_file(sql_path).to_csv(path, index=False)
        written.append(path)
    return written


def build_pillar(pillar: str, out_root: Path) -> list[Path]:
    """Concatenate a pillar's long-format SQL results into its signal file."""
    params = revelio_params(out_root) if pillar == "revelio" else None
    pillar_dir = SQL_ROOT / "signals" / pillar
    sql_files = sorted(pillar_dir.glob("*.sql")) if pillar_dir.is_dir() else []
    if pillar == "demand" and not sql_files:
        sql_files = [SQL_ROOT / "foundation" / "v0_demand_core.sql"]
    signal_frames: list[pandas.DataFrame] = []
    written: list[Path] = []
    signals_dir = out_root / "signals"
    signals_dir.mkdir(parents=True, exist_ok=True)
    for sql_path in sql_files:
        frame = run_file(sql_path, params)
        if sql_path.stem == "vendors":
            vendor_path = signals_dir / f"{pillar}_vendors.csv"
            frame.to_csv(vendor_path, index=False)
            written.append(vendor_path)
            continue
        missing = [column for column in LONG_COLUMNS if column not in frame.columns]
        if missing:
            raise PipelineError(f"{sql_path.name} must return {LONG_COLUMNS}; missing {missing}")
        signal_frames.append(frame[list(LONG_COLUMNS)])
    if signal_frames:
        signal_path = signals_dir / f"{pillar}.csv"
        pandas.concat(signal_frames, ignore_index=True).to_csv(signal_path, index=False)
        written.append(signal_path)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pillar", choices=PILLARS, help="rebuild only this pillar")
    parser.add_argument("--score-only", action="store_true", help="skip all warehouse queries")
    arguments = parser.parse_args(argv)
    out_root = score.output_root()
    try:
        if arguments.pillar:
            for path in build_pillar(arguments.pillar, out_root):
                print(f"wrote {path}")
            return 0
        if not arguments.score_only:
            markets = build_foundation(out_root)
            print(f"foundation: {len(markets)} leaf categories")
            for pillar in SCORED_PILLARS:
                for path in build_pillar(pillar, out_root):
                    print(f"wrote {path}")
            for path in build_checks(out_root):
                print(f"wrote {path}")
            score.run(out_root)
            for path in build_pillar("revelio", out_root):
                print(f"wrote {path}")
        for path in score.run(out_root):
            print(f"wrote {path}")
    except PipelineError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
