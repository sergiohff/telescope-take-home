import shutil
from pathlib import Path

import pandas as pd
import pytest

from pipeline import validate


@pytest.fixture
def tree(fixture_root: Path, tmp_path: Path) -> Path:
    copy = tmp_path / "output"
    shutil.copytree(fixture_root / "foundation", copy / "foundation")
    shutil.copytree(fixture_root / "signals", copy / "signals")
    return copy


def _errors(root: Path, stem: str) -> list[str]:
    reports = {report.path.stem: report for report in validate.validate(root)}
    return reports[stem].errors


def test_fixtures_validate_clean(tree: Path) -> None:
    reports = validate.validate(tree)
    assert {report.path.stem for report in reports} == {
        "demand", "company", "capital", "revelio", "company_vendors"}
    assert all(not report.errors for report in reports)


def test_detects_contract_violations(tree: Path) -> None:
    path = tree / "signals" / "demand.csv"
    frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    broken = pd.concat([frame, frame.head(1), pd.DataFrame([
        {"market_id": "1001", "signal_id": "NOT_A_SIGNAL", "value": "1", "n_basis": "3", "note": ""},
        {"market_id": "1001", "signal_id": "E1_young_vendor_share", "value": "0.2",
         "n_basis": "9", "note": ""},
        {"market_id": "9999", "signal_id": "W_hhi", "value": "0.1", "n_basis": "4", "note": ""},
        {"market_id": "1002", "signal_id": "W_hhi", "value": "high", "n_basis": "4", "note": ""},
    ])])
    broken.to_csv(path, index=False)
    errors = " | ".join(_errors(tree, "demand"))
    assert "unknown signal_ids: NOT_A_SIGNAL" in errors
    assert "owned by another pillar: E1_young_vendor_share" in errors
    assert "duplicate (market_id, signal_id)" in errors
    assert "not in markets.csv: 9999" in errors
    assert "non-numeric value: high" in errors


def test_missing_columns_and_unknown_owner(tree: Path) -> None:
    pd.DataFrame({"market_id": ["1001"], "signal_id": ["W_hhi"]}).to_csv(
        tree / "signals" / "demand.csv", index=False)
    assert any("missing columns" in e for e in _errors(tree, "demand"))
    shutil.copy(tree / "signals" / "capital.csv", tree / "signals" / "mystery.csv")
    assert any("not a registry owner" in e for e in _errors(tree, "mystery"))


def test_cli_exit_codes(tree: Path, monkeypatch: pytest.MonkeyPatch,
                        capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("PIPELINE_OUTPUT_DIR", str(tree))
    assert validate.main() == 0
    (tree / "signals" / "capital.csv").write_text("market_id,signal_id\n1001,X1_exit_rate\n")
    assert validate.main() == 1
    assert "[FAIL]" in capsys.readouterr().out
