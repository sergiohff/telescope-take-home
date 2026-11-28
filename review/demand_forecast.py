"""Model check B: out-of-time test of the demand signal (review growth relative to G2).

    uv run python review/demand_forecast.py

Question: does a market's review growth in one year predict its growth the next year?
Method:   growth per year relative to G2, shrunk like P1; persistence (rank correlation between
          consecutive years); a ridge forecaster trained on year 1 -> 2 and tested out of time on
          year 2 -> 3, against a persistence baseline (next year = this year).
Assumes:  output/review/review_growth_history.csv from sql/review/review_growth_history.sql
          (four 12-month windows of attributed, non-seller reviews per leaf).
Rejected: a random train/test split: it would mix years and leak the future into training.
Offline: reads output/, writes output/review/demand_forecast.{csv,md}; never touches the warehouse.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
REVIEW = REPO / "output" / "review"
MIN_REVIEWS = 50
PSEUDO_COUNT = 20.0
RIDGE_LAMBDA = 1.0


def spearman(left: pd.Series, right: pd.Series) -> float:
    """Rank correlation without scipy: Pearson on average ranks."""
    return float(np.corrcoef(left.rank().to_numpy(), right.rank().to_numpy())[0, 1])


def relative_growth(data: pd.DataFrame, year: int) -> pd.Series:
    """log growth from window year-1 to year, shrunk toward G2's ratio, minus G2's log growth."""
    current = data[f"reviews_w{year}"]
    previous = data[f"reviews_w{year - 1}"]
    g2_ratio = current.sum() / previous.sum()
    shrunk = (current + PSEUDO_COUNT * g2_ratio) / (previous + PSEUDO_COUNT)
    return np.log(shrunk) - np.log(g2_ratio)


def features_at(data: pd.DataFrame, year: int) -> pd.DataFrame:
    """Everything known at the end of window `year` (no lag before W0 exists, so g_{t-1} is not used)."""
    return pd.DataFrame({
        "growth": data[f"g{year}"],
        "log_reviews": np.log1p(data[f"reviews_w{year}"]),
        "new_product_share": data[f"new_products_w{year}"] / data[f"products_w{year}"].clip(lower=1),
        "log_products": np.log1p(data[f"products_w{year}"]),
    })


def fit_ridge(train_x: pd.DataFrame, train_y: pd.Series) -> tuple[np.ndarray, pd.Series, pd.Series]:
    mean, std = train_x.mean(), train_x.std().replace(0, 1)
    design = ((train_x - mean) / std).to_numpy()
    design = np.column_stack([np.ones(len(design)), design])
    penalty = RIDGE_LAMBDA * np.eye(design.shape[1])
    penalty[0, 0] = 0.0  # the intercept is not shrunk
    coefficients = np.linalg.solve(design.T @ design + penalty, design.T @ train_y.to_numpy())
    return coefficients, mean, std


def predict_ridge(model: tuple[np.ndarray, pd.Series, pd.Series], x: pd.DataFrame) -> np.ndarray:
    coefficients, mean, std = model
    design = ((x - mean) / std).to_numpy()
    return np.column_stack([np.ones(len(design)), design]) @ coefficients


def top_decile_hit(predicted: pd.Series, actual: pd.Series) -> float:
    cut = max(1, int(round(len(actual) * 0.10)))
    predicted_top = set(predicted.sort_values(ascending=False).index[:cut])
    actual_top = set(actual.sort_values(ascending=False).index[:cut])
    return len(predicted_top & actual_top) / cut


def main() -> int:
    history = pd.read_csv(REVIEW / "review_growth_history.csv")
    history = history[history["excluded_reason"].isna()].set_index("market_id")
    numeric = history.columns.drop("excluded_reason")
    history[numeric] = history[numeric].fillna(0)
    stable = history[(history[["reviews_w0", "reviews_w1", "reviews_w2"]] >= MIN_REVIEWS).all(axis=1)].copy()
    for year in (1, 2, 3):
        stable[f"g{year}"] = relative_growth(stable, year)

    persistence_12 = spearman(stable["g1"], stable["g2"])
    persistence_23 = spearman(stable["g2"], stable["g3"])
    # Consecutive years share a window, so count noise alone pushes their correlation negative;
    # years 1 and 3 share no window, which makes this the fair persistence test.
    persistence_13 = spearman(stable["g1"], stable["g3"])

    train_x, train_y = features_at(stable, 1), stable["g2"]
    test_x, test_y = features_at(stable, 2), stable["g3"]
    ridge = fit_ridge(train_x, train_y)
    ridge_pred = pd.Series(predict_ridge(ridge, test_x), index=test_y.index)
    baseline_pred = stable["g2"]

    def rmse(prediction: pd.Series) -> float:
        return float(np.sqrt(((prediction - test_y) ** 2).mean()))

    metrics = {
        "ridge": (spearman(ridge_pred, test_y), rmse(ridge_pred), top_decile_hit(ridge_pred, test_y)),
        "persistence": (spearman(baseline_pred, test_y), rmse(baseline_pred), top_decile_hit(baseline_pred, test_y)),
    }

    # "Today's top 15" is the learned ranking's top 15 (review/model_ranking.py).
    ranking = pd.read_csv(REPO / "output" / "model" / "ranking.csv")
    top15 = ranking.sort_values("rank").head(15)
    in_sample = top15[top15["market_id"].isin(stable.index)]
    median_g2 = stable["g2"].median()
    early_signal = int((stable.loc[in_sample["market_id"], "g2"] > median_g2).sum())

    out = pd.DataFrame({
        "growth_y2_actual": stable["g2"], "growth_y3_actual": test_y,
        "growth_y3_ridge": ridge_pred, "growth_y3_persistence": baseline_pred,
    }).round(4)
    out["in_top15_today"] = out.index.isin(top15["market_id"])
    out.to_csv(REVIEW / "demand_forecast.csv")

    coefficient_names = ["intercept", *train_x.columns]
    lines = [
        "# Model check B: does review growth persist? (out-of-time)",
        "",
        f"Markets: {len(stable)} non-excluded leaves with >= {MIN_REVIEWS} attributed reviews in each of the",
        "first three windows (W0 Oct22-Sep23, W1 Oct23-Sep24, W2 Oct24-Sep25; W3 Oct25-Sep26 is the test year).",
        f"Growth = log((R_t + {PSEUDO_COUNT:.0f}*G) / (R_t-1 + {PSEUDO_COUNT:.0f})) - log(G), G = G2-wide ratio (same shrinkage as P1).",
        "",
        "## Persistence (Spearman rank correlation between consecutive years)",
        f"- year 1 vs year 2: {persistence_12:.3f}",
        f"- year 2 vs year 3: {persistence_23:.3f}",
        f"- year 1 vs year 3 (no shared window, the fair test): {persistence_13:.3f}",
        "Consecutive years share a window, so noise in that window pushes their correlation negative.",
        "",
        "## Forecast of year-3 growth, trained on year 1 -> 2 only (out of time)",
        "| Model | Spearman with actual | RMSE | Top-decile hit rate |",
        "|---|---|---|---|",
        *[f"| {name} | {s:.3f} | {r:.3f} | {h:.0%} |" for name, (s, r, h) in metrics.items()],
        "",
        "Ridge coefficients (standardised features): "
        + ", ".join(f"{n} {c:+.3f}" for n, c in zip(coefficient_names, ridge[0])),
        "",
        f"Of today's top 15, {len(in_sample)} have enough history; {early_signal} of them already grew faster than",
        "the median market a year earlier (year 2).",
    ]
    (REVIEW / "demand_forecast.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
