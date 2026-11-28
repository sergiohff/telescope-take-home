"""CLI: check every output/signals/*.csv against contracts/signal-output.md.

    uv run python -m pipeline.validate

Prints one report per file and exits 1 when any file has errors. Warnings (missing
registry signals, markets without a row) do not fail the run, because a late pillar
is reported as missing rather than blocking everyone else.
"""

import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from pipeline.registry import BY_ID, signals_owned_by
from pipeline.score import VENDOR_FILE, output_root, signal_files

REQUIRED_COLUMNS: tuple[str, ...] = ("market_id", "signal_id", "value", "n_basis", "note")
VENDOR_COLUMNS: tuple[str, ...] = (
    "market_id", "vendor_name", "domain", "harmonic_urn", "founded_year", "headcount",
    "headcount_added_365d", "headcount_growth_365d", "stage", "last_funding_date",
)
EXAMPLE_LIMIT = 5


@dataclass
class FileReport:
    path: Path
    rows: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def render(self) -> str:
        status = "FAIL" if self.errors else "OK"
        lines = [f"[{status}] {self.path} ({self.rows} rows)"]
        lines += [f"  error: {message}" for message in self.errors]
        lines += [f"  warning: {message}" for message in self.warnings]
        return "\n".join(lines)


def _examples(values: pd.Series) -> str:
    unique = list(dict.fromkeys(str(value) for value in values))
    shown = ", ".join(unique[:EXAMPLE_LIMIT])
    return shown + (f" (+{len(unique) - EXAMPLE_LIMIT} more)" if len(unique) > EXAMPLE_LIMIT else "")


def _non_numeric(column: pd.Series) -> pd.Series:
    present = column.notna() & (column.astype(str).str.strip() != "")
    parsed = pd.to_numeric(column.where(present), errors="coerce")
    return present & parsed.isna()


def validate_signal_file(path: Path, market_ids: set[str],
                         active_market_ids: set[str]) -> FileReport:
    report = FileReport(path=path)
    frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    report.rows = len(frame)
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing_columns:
        report.errors.append(f"missing columns: {', '.join(missing_columns)}")
        return report

    owner = path.stem
    owned = {signal.signal_id for signal in signals_owned_by(owner)}
    if not owned:
        report.errors.append(f"file name '{owner}' is not a registry owner")
    unknown = frame.loc[~frame["signal_id"].isin(BY_ID), "signal_id"]
    if not unknown.empty:
        report.errors.append(f"unknown signal_ids: {_examples(unknown)}")
    foreign = frame.loc[frame["signal_id"].isin(BY_ID) & ~frame["signal_id"].isin(owned),
                        "signal_id"]
    if not foreign.empty:
        report.errors.append(f"signal_ids owned by another pillar: {_examples(foreign)}")

    duplicated = frame[frame.duplicated(["market_id", "signal_id"], keep=False)]
    if not duplicated.empty:
        pairs = duplicated["market_id"] + "/" + duplicated["signal_id"]
        report.errors.append(f"duplicate (market_id, signal_id) rows: {_examples(pairs)}")

    unknown_markets = frame.loc[~frame["market_id"].isin(market_ids), "market_id"]
    if not unknown_markets.empty:
        report.errors.append(f"market_ids not in markets.csv: {_examples(unknown_markets)}")

    for column in ("value", "n_basis"):
        bad = frame.loc[_non_numeric(frame[column]), column]
        if not bad.empty:
            report.errors.append(f"non-numeric {column}: {_examples(bad)}")
    empty_basis = int((frame["n_basis"].str.strip() == "").sum())
    if empty_basis:
        report.warnings.append(f"{empty_basis} rows have an empty n_basis")

    present_signals = set(frame["signal_id"])
    absent = sorted(owned - present_signals)
    if absent:
        report.warnings.append(f"registry signals not delivered: {', '.join(absent)}")
    for signal_id in sorted(owned & present_signals):
        covered = set(frame.loc[frame["signal_id"] == signal_id, "market_id"])
        uncovered = active_market_ids - covered
        if uncovered:
            report.warnings.append(
                f"{signal_id}: {len(uncovered)} non-excluded markets have no row")
    null_values = int((frame["value"].str.strip() == "").sum())
    if null_values:
        report.warnings.append(f"{null_values} null values (allowed; check notes)")
    return report


def validate_vendor_file(path: Path, market_ids: set[str]) -> FileReport:
    report = FileReport(path=path)
    frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    report.rows = len(frame)
    missing_columns = [column for column in VENDOR_COLUMNS if column not in frame.columns]
    if missing_columns:
        report.errors.append(f"missing columns: {', '.join(missing_columns)}")
        return report
    unknown_markets = frame.loc[~frame["market_id"].isin(market_ids), "market_id"]
    if not unknown_markets.empty:
        report.errors.append(f"market_ids not in markets.csv: {_examples(unknown_markets)}")
    bad = frame.loc[_non_numeric(frame["headcount_added_365d"]), "headcount_added_365d"]
    if not bad.empty:
        report.errors.append(f"non-numeric headcount_added_365d: {_examples(bad)}")
    over_limit = frame.groupby("market_id").size()
    over_limit = over_limit[over_limit > 20]
    if not over_limit.empty:
        report.warnings.append(f"markets with more than 20 vendors: {_examples(over_limit.index.to_series())}")
    return report


def validate(root: Path) -> list[FileReport]:
    markets = pd.read_csv(root / "foundation" / "markets.csv", dtype=str, keep_default_na=False)
    market_ids = set(markets["market_id"])
    active = set(markets.loc[markets["excluded_reason"].str.strip() == "", "market_id"])
    reports = [validate_signal_file(path, market_ids, active)
               for path in signal_files(root / "signals")]
    vendor_path = root / "signals" / VENDOR_FILE
    if vendor_path.exists():
        reports.append(validate_vendor_file(vendor_path, market_ids))
    return reports


def main() -> int:
    root = output_root()
    markets_path = root / "foundation" / "markets.csv"
    if not markets_path.exists():
        print(f"[FAIL] {markets_path} not found; signals cannot be checked without it")
        return 1
    reports = validate(root)
    if not reports:
        print(f"no signal files under {root / 'signals'}")
    for report in reports:
        print(report.render())
    return 1 if any(report.errors for report in reports) else 0


if __name__ == "__main__":
    sys.exit(main())
