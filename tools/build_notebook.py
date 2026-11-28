"""Generates walkthrough.ipynb from code, so the notebook is reviewable as a diff.

    uv run python -m tools.build_notebook

The notebook reads pipeline outputs only (PIPELINE_OUTPUT_DIR, default "output");
it never queries the warehouse.
"""

from pathlib import Path

import nbformat
from nbformat.notebooknode import NotebookNode

REPO_ROOT = Path(__file__).resolve().parent.parent
NOTEBOOK_PATH = REPO_ROOT / "walkthrough.ipynb"

INTRO = """# Which B2B software markets should we look at next?

**Question.** Where can a new, venture-backed entrant still win, and who is already building there?

**Market.** A G2 leaf category: a category with at least one product and no child categories.
Markets named "Other ..." and service categories are excluded up front.

**Method.** Gates remove markets that are too small, consumer-heavy, not software or shrinking.
Every remaining signal becomes a percentile among qualified markets; pillar scores average
their signals; the total is a weighted average of pillars (weights in `pipeline/config.py`)."""

SETUP = """import sys
from pathlib import Path

ROOT = Path.cwd() if (Path.cwd() / "pipeline").exists() else Path.cwd().parent
sys.path.insert(0, str(ROOT))

import matplotlib.pyplot as plt
import pandas as pd

from pipeline import config
from pipeline.registry import BY_ID, PILLARS
from pipeline.report import (annotation_lines, main_risk_line, qualified_ranked,
                             robustness_table, shortlist_table, watchlist_table,
                             who_to_call_lines, whitespace_line, why_now_lines)
from pipeline.report_phrases import PILLAR_LABELS
from pipeline.score import load_inputs, output_root
from pipeline.scoring import score_markets

pd.set_option("display.max_colwidth", 90)
root = output_root() if output_root().is_absolute() else ROOT / output_root()
inputs = load_inputs(root)
result = score_markets(inputs.markets, inputs.signals)
ranked = qualified_ranked(result)
print(f"Outputs read from {root}")
print(f"Markets: {len(inputs.markets)}, qualified: {len(ranked)}")
print(f"Missing signal files: {', '.join(inputs.missing_pillar_files) or 'none'}")"""

FUNNEL = """steps = [result.gate_funnel]
if inputs.foundation_funnel is not None:
    steps.insert(0, inputs.foundation_funnel[["step", "markets_remaining"]])
watchlist_row = pd.DataFrame([{"step": "watchlist",
                               "markets_remaining": int((result.scored["status"] == "watchlist").sum())}])
pd.concat([*steps, watchlist_row], ignore_index=True)"""

DISTRIBUTIONS = """key_signals = ["P1_review_growth_rel", "W_top3_share", "E1_young_vendor_share",
               "T1_young_headcount_growth"]
qualified_values = result.values.reindex(ranked["market_id"])
figure, axes = plt.subplots(1, 4, figsize=(14, 3))
for axis, signal_id in zip(axes, key_signals):
    column = qualified_values.get(signal_id, pd.Series(dtype=float)).dropna()
    axis.hist(column, bins=15, color="#4c72b0")
    axis.set_title(signal_id, fontsize=9)
    axis.set_xlabel(BY_ID[signal_id].n_basis, fontsize=8)
figure.suptitle(f"Key signals across {len(ranked)} qualified markets", fontsize=10)
figure.tight_layout()
plt.show()"""

SHORTLIST = """shortlist = shortlist_table(result)
shortlist[["rank", "tier", "market_name", "parent_name", "total", "whitespace_path",
           "robust", "low_confidence", "missing_pillars", "why_now"]].round(1)"""

WATCHLIST = "watchlist_table(result).round(2)"

HEATMAP = """top = ranked.head(15).set_index("market_name")[list(PILLARS)]
figure, axis = plt.subplots(figsize=(9, 6))
image = axis.imshow(top.to_numpy(dtype=float), cmap="viridis", vmin=0, vmax=100, aspect="auto")
axis.set_xticks(range(len(PILLARS)), [PILLAR_LABELS[p] for p in PILLARS], rotation=30, ha="right")
axis.set_yticks(range(len(top)), top.index)
for row in range(top.shape[0]):
    for column in range(top.shape[1]):
        value = top.iat[row, column]
        label = "-" if pd.isna(value) else f"{value:.0f}"
        axis.text(column, row, label, ha="center", va="center", fontsize=7, color="white")
figure.colorbar(image, ax=axis, label="pillar score (percentile)")
axis.set_title("Pillar scores, top 15")
figure.tight_layout()
plt.show()"""

ROBUSTNESS = "robustness_table(result).head(15)"

DEEP_DIVE_HELPER = """def deep_dive(market_id: str) -> None:
    market = result.scored.set_index("market_id").loc[market_id]
    market = pd.concat([pd.Series({"market_id": market_id}), market])
    print(f"#{market['rank']} {market['market_name']} (parent: {market['parent_name']}), "
          f"score {market['total']:.1f}, robust: {market['robust']}")
    print("Why now:")
    for line in why_now_lines(result, market_id):
        print(f"  - {line}")
    print(f"Whitespace: {whitespace_line(result, market)}")
    print(f"Main risk: {main_risk_line(market)}")
    print("Who to call:")
    for line in who_to_call_lines(inputs.vendors, market_id):
        print(f"  - {line}")
    for note in annotation_lines(result, market):
        print(f"Note: {note}")
    display(market[list(PILLARS)].to_frame("pillar score").T.round(1))


deep_dive(ranked.iloc[0]["market_id"])"""

DEEP_DIVE_COMPLACENCY = """complacent = ranked[ranked["whitespace_path"] == "complacency"]
if complacent.empty:
    print("No qualified market wins whitespace on the complacency path.")
else:
    deep_dive(complacent.iloc[0]["market_id"])"""

WEIGHTS = """partner_weights = dict(config.WEIGHTS)
# Edit or extend this line and re-run the cell; weights need not sum to 1.
partner_weights.update({"exit": 0.05, "talent": 0.20})
print(partner_weights)
rescored = score_markets(inputs.markets, inputs.signals, partner_weights).scored
comparison = ranked[["market_id", "market_name", "rank"]].merge(
    rescored[["market_id", "rank", "total"]], on="market_id", suffixes=("_base", "_new"))
comparison["change"] = comparison["rank_base"] - comparison["rank_new"]
comparison.sort_values("rank_new").head(15).round(1)"""

LIMITATIONS = """## Limitations

- (to be written after the final run)
- (to be written after the final run)
- (to be written after the final run)"""


def build() -> NotebookNode:
    markdown, code = nbformat.v4.new_markdown_cell, nbformat.v4.new_code_cell
    cells = [
        markdown(INTRO),
        code(SETUP),
        markdown("## 1. Gate funnel\n\nHow many markets survive each gate, in contract order."),
        code(FUNNEL),
        markdown("## 2. Key signals across qualified markets"),
        code(DISTRIBUTIONS),
        markdown("## 3. Shortlist\n\nTop 5 in depth (see `output/report.md`), the next 10, "
                 "then the watchlist."),
        code(SHORTLIST),
        code(WATCHLIST),
        markdown("## 4. Pillar scores for the top 15"),
        code(HEATMAP),
        markdown("## 5. Robustness\n\nRank under equal weights and with each pillar dropped."),
        code(ROBUSTNESS),
        markdown("## 6. Deep dives\n\nThe top-ranked market, then the best market whose "
                 "whitespace comes from complacent incumbents."),
        code(DEEP_DIVE_HELPER),
        code(DEEP_DIVE_COMPLACENCY),
        markdown("## 7. Change the weights"),
        code(WEIGHTS),
        markdown(LIMITATIONS),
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
