"""The learned ranking: weights learned from history, applied to today's markets, then stress-tested.

    uv run python review/model_ranking.py

Question: which in-scope markets look most like the ones that went on to attract early-stage capital?
Method:   1. Learn: ridge regression (Hoerl & Kennard 1970) on markets as of Sep 2024 (features from
             review_growth_history.csv + backtest_labels.csv) -> early-stage rounds per product in
             Oct 2024 - Sep 2026. The standardised coefficients are the weights.
          2. Validate: 5-fold cross-validation grouped by parent category (Roberts et al. 2017).
          3. Rank: the same model applied to the same features measured today (current_features.csv),
             over markets that pass the scope gates G1-G4 (enough evidence, business buyers, software).
          4. Verify: 1,000 bootstrap refits, resampling parent categories, give each market's probability
             of staying in the top 15 when the learned weights are uncertain.
Assumes:  The relation learned in 2024 -> 2026 still holds for 2026 -> 2028.
Rejected: Hand-set weights (no evidence behind them) and growth as a gate (review growth does not persist,
          see output/review/demand_forecast.md).
Offline: reads output/, writes output/model/; never touches the warehouse.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from review import backtest  # noqa: E402

MODEL = ROOT / "output" / "model"
FEATURES = backtest.FEATURES
PLAIN = {
    "growth_w1": "review growth vs G2",
    "log_reviews_w1": "review volume",
    "new_product_share_w1": "share of new products",
    "early_rounds_per_product": "early-stage rounds per product",
    "log_parent_exits": "exits in the parent category",
}
TOP_N = 15
BOOTSTRAPS = 1_000
SCOPE_GATES = ["gate_G1", "gate_G2", "gate_G3", "gate_G4"]


def current_features() -> pd.DataFrame:
    """Today's values of the training features, named like the training columns."""
    history = pd.read_csv(ROOT / "output" / "review" / "review_growth_history.csv")
    current = pd.read_csv(MODEL / "current_features.csv")
    frame = history.merge(current, on="market_id")
    frame = frame[frame["excluded_reason"].isna() & (frame["reviews_w3"] >= backtest.MIN_REVIEWS)
                  & (frame["products_w3"] > 0)].copy()
    ratio = history["reviews_w3"].sum() / history["reviews_w2"].sum()
    frame["growth_w1"] = (np.log((frame["reviews_w3"] + backtest.SHRINK * ratio) / (frame["reviews_w2"] + backtest.SHRINK))
                          - np.log(ratio))
    frame["log_reviews_w1"] = np.log(frame["reviews_w3"])
    frame["new_product_share_w1"] = frame["new_products_w3"] / frame["products_w3"]
    frame["early_rounds_per_product"] = frame["rounds_feature"] / frame["products_w3"]
    frame["log_parent_exits"] = np.log1p(frame["parent_exits"])
    return frame.reset_index(drop=True)


def fit(train: pd.DataFrame) -> tuple[pd.Series, pd.Series, pd.Series, float]:
    """Ridge on standardised features; returns coefficients, the scaling and the intercept."""
    mean, std = train[FEATURES].mean(), train[FEATURES].std(ddof=0)
    x = ((train[FEATURES] - mean) / std).to_numpy(float)
    y = train["label"].to_numpy(float)
    return pd.Series(backtest.ridge_fit(x, y), index=FEATURES), mean, std, float(y.mean())


def predict(model: tuple[pd.Series, pd.Series, pd.Series, float], frame: pd.DataFrame) -> pd.Series:
    coefficients, mean, std, intercept = model
    return ((frame[FEATURES] - mean) / std) @ coefficients + intercept


def in_scope(scored: pd.DataFrame) -> pd.Series:
    return (scored[SCOPE_GATES] == "pass").all(axis=1)


def main() -> int:
    MODEL.mkdir(parents=True, exist_ok=True)
    train = backtest.build_frame()
    model = fit(train)
    oof = backtest.grouped_oof(train[FEATURES].to_numpy(float), train["label"].to_numpy(float),
                               train["parent_group"].to_numpy())
    oof_rho = backtest.spearman(pd.Series(oof), train["label"])

    scored = pd.read_csv(ROOT / "output" / "foundation" / "gates.csv")
    scope = scored[in_scope(scored)][["market_id", "market_name", "parent_name", "coverage"]]
    # Whitespace shown beside the score: share of reviews held by the 3 largest vendors (lower = more room).
    # It exists for every in-scope market, unlike a percentile pillar computed on a subset.
    demand = pd.read_csv(ROOT / "output" / "signals" / "demand.csv")
    top3 = demand[demand["signal_id"] == "W_top3_share"][["market_id", "value"]].rename(columns={"value": "top3_share"})
    scope = scope.merge(top3, on="market_id", how="left")
    today = current_features().merge(scope, on="market_id")
    # G2 names carry stray tabs and trailing spaces; strip them for display only.
    for column in ("market_name", "parent_name"):
        today[column] = today[column].astype(str).str.split().str.join(" ")
    today["model_score"] = predict(model, today)
    today = today.sort_values(["model_score", "market_id"], ascending=[False, True]).reset_index(drop=True)
    today["rank"] = np.arange(1, len(today) + 1)

    # Verification: refit on bootstrap samples of parent categories and count top-15 appearances.
    rng = np.random.default_rng(42)
    groups = train["parent_group"].unique()
    hits = pd.Series(0, index=today["market_id"])
    coefficient_draws = []
    for _ in range(BOOTSTRAPS):
        sample_groups = rng.choice(groups, size=len(groups), replace=True)
        sample = pd.concat([train[train["parent_group"] == g] for g in sample_groups], ignore_index=True)
        draw = fit(sample)
        coefficient_draws.append(draw[0])
        scores = pd.Series(predict(draw, today).to_numpy(), index=today["market_id"])
        hits[scores.nlargest(TOP_N).index] += 1
    today["p_top15"] = today["market_id"].map(hits / BOOTSTRAPS)
    draws = pd.DataFrame(coefficient_draws)

    coefficients = pd.DataFrame({
        "feature": FEATURES,
        "meaning": [PLAIN[f] for f in FEATURES],
        "weight": model[0].round(4).to_numpy(),
        "weight_share": (model[0].abs() / model[0].abs().sum()).round(3).to_numpy(),
        "bootstrap_p5": draws.quantile(0.05).round(4).to_numpy(),
        "bootstrap_p95": draws.quantile(0.95).round(4).to_numpy(),
    })
    coefficients.to_csv(MODEL / "weights.csv", index=False)

    contributions = ((today[FEATURES] - model[1]) / model[2]) * model[0]
    today["main_driver"] = contributions.idxmax(axis=1).map(PLAIN)
    keep = ["rank", "market_id", "market_name", "parent_name", "model_score", "p_top15", "main_driver",
            *FEATURES, "rounds_feature", "products_w3", "reviews_w3", "top3_share", "coverage"]
    today[keep].round(4).to_csv(MODEL / "ranking.csv", index=False)

    top = today.head(TOP_N)
    stable = int((top["p_top15"] >= 0.8).sum())
    lines = [
        "# Learned ranking: summary",
        "",
        f"Trained on {len(train)} markets as of Sep 2024 (target: early-stage rounds per product, Oct 2024 - Sep 2026).",
        f"Out-of-fold rank correlation, grouped by parent category: {oof_rho:.3f}.",
        f"Ranked today: {len(today)} markets that pass the scope gates G1-G4 and have >= {backtest.MIN_REVIEWS:.0f} reviews in the last year.",
        f"Of today's top {TOP_N}, {stable} stay in the top {TOP_N} in at least 80% of {BOOTSTRAPS} bootstrap refits.",
        "",
        "## Learned weights (standardised; 90% bootstrap interval)",
        "",
        "| Signal | Weight | Share | 90% interval |",
        "|---|---|---|---|",
        *[f"| {r.meaning} | {r.weight:+.3f} | {r.weight_share:.0%} | {r.bootstrap_p5:+.3f} to {r.bootstrap_p95:+.3f} |"
          for r in coefficients.itertuples()],
        "",
        f"## Top {TOP_N}",
        "",
        "| Rank | Market | Parent | P(top 15) | Main driver |",
        "|---|---|---|---|---|",
        *[f"| {r.rank} | {r.market_name} | {r.parent_name} | {r.p_top15:.0%} | {r.main_driver} |" for r in top.itertuples()],
    ]
    (MODEL / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
