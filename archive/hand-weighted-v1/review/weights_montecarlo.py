"""Monte Carlo over the pillar weights (SMAA): how stable is the top 15 if we doubt our weights?

    uv run python review/weights_montecarlo.py

Question: how likely is each qualified market to land in the top 15 / top 5 across many weightings?
Method: sample pillar weights (Dirichlet), recompute totals vectorised with the same per-market
        renormalisation as scoring.weighted_total, rank descending, ties by market_id.
Assumes: pillar scores and the qualified set stay fixed; only the 6 scored weights vary (leadership out).
Rejected: calling score_markets 10,000 times (slow, and gates/percentiles do not depend on weights).
Offline: reads output/, writes output/review/weights_montecarlo.{csv,md}; never touches the warehouse.
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from pipeline import config, scoring  # noqa: E402
from pipeline.score import load_inputs  # noqa: E402

DRAWS = 10_000
SEED = 42
TOP_N = 15
TOP_SMALL = 5
CONCENTRATION = 20.0
OUT_DIR = REPO / "output" / "review"


def sampled_ranks(P: np.ndarray, M: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Rank (1 = best) of every market under every weight row; columns are pre-sorted by market_id."""
    totals = (P @ weights.T) / (M @ weights.T)  # n x k
    totals = np.where(np.isnan(totals), -np.inf, totals)
    order = np.argsort(-totals, axis=0, kind="stable")  # stable => ties go to lower market_id
    ranks = np.empty_like(order)
    columns = np.arange(order.shape[1])
    ranks[order, columns] = np.arange(1, order.shape[0] + 1)[:, None]
    return ranks


def summarise(ranks: np.ndarray, prefix: str, index: pd.Index) -> pd.DataFrame:
    return pd.DataFrame({
        f"{prefix}_p_top15": (ranks <= TOP_N).mean(axis=1),
        f"{prefix}_p_top5": (ranks <= TOP_SMALL).mean(axis=1),
        f"{prefix}_median_rank": np.median(ranks, axis=1),
        f"{prefix}_rank_p5": np.percentile(ranks, 5, axis=1),
        f"{prefix}_rank_p95": np.percentile(ranks, 95, axis=1),
    }, index=index)


def md_table(frame: pd.DataFrame) -> str:
    lines = ["| " + " | ".join(frame.columns) + " |", "|" + "---|" * len(frame.columns)]
    lines += ["| " + " | ".join(str(v) for v in row) + " |" for row in frame.itertuples(index=False)]
    return "\n".join(lines)


def main() -> int:
    inputs = load_inputs(REPO / "output")
    result = scoring.score_markets(inputs.markets, inputs.signals)
    scored = result.scored
    qualified = scored[scored["status"] == "qualified"].sort_values("market_id")
    pillars = [p for p, w in config.WEIGHTS.items() if w > 0]
    base_w = np.array([config.WEIGHTS[p] for p in pillars])
    P_frame = qualified[pillars].astype(float)
    P = P_frame.fillna(0).to_numpy()
    M = P_frame.notna().to_numpy().astype(float)
    ids = qualified["market_id"].astype(str).to_numpy()
    index = pd.Index(ids, name="market_id")

    shortlist = pd.read_csv(REPO / "output" / "shortlist.csv", dtype={"market_id": str})
    today_top = set(shortlist.sort_values("rank").head(TOP_N)["market_id"])

    rng = np.random.default_rng(SEED)
    sanity = sampled_ranks(P, M, rng.dirichlet(1e6 * base_w / base_w.sum(), size=1000))
    sane_top = {m for m, r in zip(ids, sanity[:, 0]) if r <= TOP_N}
    sane_all = all(set(ids[sanity[:, j] <= TOP_N]) == today_top for j in range(sanity.shape[1]))
    sanity_line = (f"alpha = 1e6*w: sampled top 15 equals today's top 15 in "
                   f"{'ALL' if sane_all else 'NOT all'} 1000 draws "
                   f"(first draw overlap {len(sane_top & today_top)}/{TOP_N}).")
    print(sanity_line)

    rng = np.random.default_rng(SEED)
    flat = summarise(sampled_ranks(P, M, rng.dirichlet(np.ones(len(pillars)), size=DRAWS)), "any", index)
    rng = np.random.default_rng(SEED)
    near = summarise(sampled_ranks(P, M, rng.dirichlet(CONCENTRATION * base_w / base_w.sum(), size=DRAWS)),
                     "near", index)

    table = pd.concat([flat, near], axis=1)
    table.insert(0, "market_name", qualified["market_name"].to_numpy())
    table.insert(1, "today_rank", qualified["rank"].astype(int).to_numpy())
    table = table.sort_values(["any_p_top15", "today_rank"], ascending=[False, True])
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    table.round(4).reset_index().to_csv(OUT_DIR / "weights_montecarlo.csv", index=False)

    def top10(prefix: str) -> str:
        t = table.sort_values([f"{prefix}_p_top15", "today_rank"], ascending=[False, True]).head(10)
        return md_table(pd.DataFrame({
            "market": t["market_name"], "today": t["today_rank"],
            "P(top 15)": (t[f"{prefix}_p_top15"] * 100).round(1).astype(str) + "%",
            "P(top 5)": (t[f"{prefix}_p_top5"] * 100).round(1).astype(str) + "%",
            "median rank": t[f"{prefix}_median_rank"],
            "rank p5-p95": t[f"{prefix}_rank_p5"].astype(int).astype(str) + "-" + t[f"{prefix}_rank_p95"].astype(int).astype(str),
        }))

    today = table[table.index.isin(today_top)]
    def below(prefix: str) -> str:
        t = today[today[f"{prefix}_p_top15"] < 0.5].sort_values("today_rank")
        if t.empty:
            return "none"
        return "; ".join(f"{r.market_name} (today #{r.today_rank}, {r[f'{prefix}_p_top15']*100:.0f}%)"
                         for _, r in t.iterrows())

    stable = int((today["any_p_top15"] >= 0.5).sum())
    best = today.sort_values("any_p_top15", ascending=False).iloc[0]
    md = f"""# Monte Carlo over the pillar weights

{DRAWS:,} draws per sampler, seed {SEED}, {len(table)} qualified markets, pillars: {', '.join(pillars)}.

## Sanity check
{sanity_line}

## Top 10 by P(top 15), any weighting (Dirichlet alpha = 1)
{top10('any')}

## Top 10 by P(top 15), near our judgment (Dirichlet alpha = 20*w/sum(w))
{top10('near')}

## Today's top 15 that fall below 50% P(top 15)
- Any weighting: {below('any')}
- Near our judgment: {below('near')}

## Plain reading
{best['market_name']} is in the top 15 under {best['any_p_top15']*100:.0f}% of all possible weightings, so it does not depend on our weights.
{stable} of today's 15 stay in the top 15 in at least half of all weightings; the others are there partly because of how we chose to weight the pillars.
When weights only wobble around our judgment, the list is steadier (see the second table), so the roughly-right weights matter less than the choice of which pillars to include.
"""
    (OUT_DIR / "weights_montecarlo.md").write_text(md)
    print(top10("any"))
    print("below 50% any:", below("any"))
    print("below 50% near:", below("near"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
