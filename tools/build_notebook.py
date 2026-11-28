"""Generates walkthrough.ipynb from code, so the notebook is reviewable as a diff.

    uv run python -m tools.build_notebook

The cell text lives in tools/notebook_text.py (markdown) and tools/notebook_code.py (code).
The notebook reads pipeline outputs only (PIPELINE_OUTPUT_DIR, default "output");
it never queries the warehouse.
"""

from pathlib import Path

import nbformat
from nbformat.notebooknode import NotebookNode

from tools import notebook_code as code
from tools import notebook_text as text

REPO_ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK_PATH = REPO_ROOT / "walkthrough.ipynb"

CELLS: list[tuple[str, str]] = [
    ("markdown", text.INTRO),
    ("code", code.SETUP),
    ("code", code.HELPERS),
    ("markdown", text.ANSWER),
    ("code", code.ANSWER),
    ("markdown", text.DATA_INTRO),
    ("code", code.SOURCE_TABLE),
    ("code", code.FLOW),
    ("markdown", text.DATA_FLOW),
    ("markdown", text.ETIQUETTE),
    ("code", code.GUARD_DEMO),
    ("code", code.QUERY_LOG),
    ("markdown", text.PREP_INTRO),
    ("markdown", text.MARKETS_MD),
    ("code", code.MARKETS),
    ("markdown", text.GATES_INTRO),
    ("code", code.THRESHOLDS),
    ("markdown", text.GATES_WHY),
    ("markdown", text.GATES_FUNNEL_MD),
    ("code", code.GATE_FUNNEL),
    ("markdown", text.GATES_SOURCE_MD),
    ("code", code.NEAR_MISSES),
    ("markdown", text.RIDGE_INTRO),
    ("markdown", text.FEATURES_MD),
    ("code", code.RIDGE_LOAD),
    ("markdown", text.WHY_RIDGE),
    ("code", code.RIDGE_FIT),
    ("markdown", text.CV_MD),
    ("code", code.CV_CODE),
    ("markdown", text.CV_SCATTER_MD),
    ("code", code.OOF_SCATTER),
    ("markdown", text.WEIGHTS_MD),
    ("code", code.WEIGHTS),
    ("markdown", text.WEIGHTS_READ),
    ("markdown", text.GROWTH_INTRO),
    ("code", code.GROWTH_CALC),
    ("code", code.GROWTH_PLOT),
    ("markdown", text.GROWTH_CONC),
    ("markdown", text.RANK_INTRO),
    ("markdown", text.RANK_CHART),
    ("code", code.SCORES),
    ("markdown", text.TRUST_INTRO),
    ("code", code.STABILITY),
    ("code", code.STABILITY_PRINT),
    ("markdown", text.SHORTLIST_INTRO),
    ("code", code.SHORTLIST),
    ("markdown", text.WHO_MD),
    ("code", code.WHO_TO_CALL),
    ("markdown", text.LIMITS2),
    ("markdown", text.APPENDIX2),
]


def build() -> NotebookNode:
    cells = [
        nbformat.v4.new_markdown_cell(source) if kind == "markdown" else nbformat.v4.new_code_cell(source)
        for kind, source in CELLS
    ]
    notebook = nbformat.v4.new_notebook(cells=cells)
    notebook.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3",
                                       "language": "python"}
    notebook.metadata["language_info"] = {"name": "python"}
    for index, cell in enumerate(notebook.cells):
        cell["id"] = f"cell-{index:02d}"
    return notebook


def write(path: Path = NOTEBOOK_PATH) -> Path:
    nbformat.write(build(), path)
    return path


if __name__ == "__main__":
    print(f"wrote {write()}")
