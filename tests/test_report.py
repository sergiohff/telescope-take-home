import os
import shutil
from pathlib import Path

import nbformat
import pandas as pd
import pytest
from nbconvert.preprocessors import ExecutePreprocessor

from pipeline import config
from pipeline.report import main_risk_line, shortlist_table, who_to_call_lines, whitespace_line
from pipeline.score import run
from pipeline.scoring import ScoringResult
from tools.build_notebook import NOTEBOOK_PATH, REPO_ROOT, build


@pytest.fixture(scope="module")
def scored_tree(fixture_root: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    copy = tmp_path_factory.mktemp("scored") / "output"
    shutil.copytree(fixture_root, copy)
    run(copy)
    return copy


def test_score_cli_writes_every_output(scored_tree: Path) -> None:
    for name in ("scored_markets.csv", "shortlist.csv", "watchlist.csv", "robustness.csv",
                 "report.md"):
        assert (scored_tree / name).exists(), name
    scored = pd.read_csv(scored_tree / "scored_markets.csv", dtype={"market_id": str})
    assert len(scored) == 60
    shortlist = pd.read_csv(scored_tree / "shortlist.csv")
    assert len(shortlist) == config.SHORTLIST_DEPTH + config.SHORTLIST_NEXT
    assert (shortlist["tier"] == "depth").sum() == config.SHORTLIST_DEPTH
    watchlist = pd.read_csv(scored_tree / "watchlist.csv", dtype={"market_id": str})
    assert set(watchlist["market_id"]) == {"1007", "1008"}


def test_report_layout(scored_tree: Path) -> None:
    text = (scored_tree / "report.md").read_text()
    order = ["# Where to look next", "## Run", "## Gate funnel", "## Top 5", "### 1. ",
             "### 5. ", "## The next 10", "## Watchlist", "## How to read this"]
    positions = [text.index(heading) for heading in order]
    assert positions == sorted(positions)
    for label in ("**Why now**", "**Whitespace:**", "**Main risk:**", "**Who to call**"):
        assert text.count(label) == config.SHORTLIST_DEPTH
    assert "attribution_mode: product_leaf_split" in text
    assert "Data Observability" in text


def test_report_has_no_emoji(scored_tree: Path) -> None:
    text = (scored_tree / "report.md").read_text()
    assert all(ord(character) < 0x2000 for character in text)


def test_complacency_line_shows_incumbent_values(result: ScoringResult) -> None:
    market = result.scored.set_index("market_id").loc["1002"].copy()
    market["market_id"] = "1002"
    line = whitespace_line(result, market)
    assert line.startswith("Complacent incumbents.")
    assert "0.55 stars" in line and "41%" in line


def test_main_risk_names_weakest_pillar() -> None:
    market = pd.Series({"whitespace": 70.0, "pull": 12.0, "emerging": 50.0, "exit": None,
                        "talent": 66.0, "buyer": 90.0, "leadership": 40.0})
    assert main_risk_line(market).startswith("Demand pull (12/100)")
    strong = market.fillna(80.0).replace(12.0, 85.0).replace(40.0, 75.0).replace(50.0, 61.0)
    assert main_risk_line(strong).startswith("No pillar below")


def test_who_to_call_orders_by_headcount_added(result: ScoringResult) -> None:
    vendors = pd.DataFrame([
        {"market_id": "x", "vendor_name": "Small", "domain": "small.com", "headcount": 20,
         "headcount_added_365d": 5, "stage": "Seed", "last_funding_date": "2026-01-01"},
        {"market_id": "x", "vendor_name": "Big", "domain": "big.com", "headcount": 200,
         "headcount_added_365d": 80, "stage": None, "last_funding_date": None},
    ])
    lines = who_to_call_lines(vendors, "x")
    assert lines[0].startswith("Big (big.com): stage unknown, last funded unknown, +80")
    assert who_to_call_lines(None, "x") == ["No young-vendor detail in this run."]
    assert shortlist_table(result)["why_now"].str.len().gt(0).all()


def test_committed_notebook_is_current() -> None:
    committed = nbformat.read(NOTEBOOK_PATH, as_version=4)
    fresh = build()
    assert [cell.source for cell in committed.cells] == [cell.source for cell in fresh.cells]


def test_notebook_executes_against_fixtures(fixture_root: Path,
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PIPELINE_OUTPUT_DIR", str(fixture_root))
    monkeypatch.setenv("MPLBACKEND", "Agg")
    notebook = build()
    executor = ExecutePreprocessor(timeout=180, kernel_name="python3")
    executor.preprocess(notebook, {"metadata": {"path": str(REPO_ROOT)}})
    outputs = [output for cell in notebook.cells if cell.cell_type == "code"
               for output in cell.get("outputs", [])]
    assert not [output for output in outputs if output.get("output_type") == "error"]
    text = "".join(str(output.get("text", "")) for output in outputs)
    assert str(fixture_root) in text and os.environ["PIPELINE_OUTPUT_DIR"] in text
