"""Top-15 overlap between a saved baseline shortlist and the current one.

    uv run python review/compare_top15.py output/review/top15_baseline.csv output/shortlist.csv

Used in phase 2 to record, for every change, which markets entered and left the top 15.
"""

import sys

import pandas as pd


def top15(path: str) -> list[str]:
    frame = pd.read_csv(path).sort_values("rank").head(15)
    return list(frame["market_name"])


def main() -> int:
    before, after = top15(sys.argv[1]), top15(sys.argv[2])
    entered = [name for name in after if name not in before]
    left = [name for name in before if name not in after]
    print(f"overlap {15 - len(left)}/15")
    print(f"in:  {', '.join(entered) or '-'}")
    print(f"out: {', '.join(left) or '-'}")
    for rank, name in enumerate(after, start=1):
        moved = before.index(name) + 1 if name in before else None
        print(f"{rank:>2} {name}" + (f" (was {moved})" if moved and moved != rank else
                                     " (new)" if moved is None else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
