"""Shared setup for the offline methodology review (q1-q8).

Reads output/ and rescores in memory with pipeline.scoring.score_markets; writes nothing and
never touches the warehouse. Run from the repo root: `uv run python review/methodology/q4.py`.
Written by the methodology-reviewer agent (critic, read-only); paths made repo-relative by the
supervisor when the scripts were moved out of the scratchpad.
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

import numpy as np  # noqa: E402,F401  (used by the q*.py scripts via star import)
import pandas as pd  # noqa: E402,F401

from pipeline import config  # noqa: E402,F401
from pipeline.registry import scored_signals  # noqa: E402,F401
from pipeline.score import load_inputs  # noqa: E402
from pipeline.scoring import score_markets  # noqa: E402

inp = load_inputs(REPO / "output")
M, S = inp.markets, inp.signals


def run(weights=None, signals=None):
    return score_markets(M, S if signals is None else signals, weights)


def top(r, n=15):
    s = r.scored.dropna(subset=["rank"]).sort_values("rank")
    return list(s.market_id[:n])


names = dict(zip(M.market_id, M.market_name))
