"""Model A: backtest with a proxy label. Offline on market-level CSVs.

Features are as of 2024-09-30 (windows W0, W1); label = early rounds 2024-10..2026-09 per
active W1 product. Numpy/pandas only.
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output" / "review"
FEATURES = ["growth_w1", "log_reviews_w1", "new_product_share_w1", "early_rounds_per_product", "log_parent_exits"]
SHRINK = 20.0
MIN_REVIEWS = 50.0
LAMBDA = 1.0
FOLDS = 5


def zscore(frame: pd.DataFrame) -> pd.DataFrame:
    return (frame - frame.mean()) / frame.std(ddof=0)


def spearman(a: pd.Series, b: pd.Series) -> float:
    return float(a.rank().corr(b.rank()))


def build_frame() -> pd.DataFrame:
    growth = pd.read_csv(OUT / "review_growth_history.csv")
    labels = pd.read_csv(OUT / "backtest_labels.csv")
    markets = pd.read_csv(ROOT / "output" / "foundation" / "markets.csv")[["market_id", "parent_id"]]
    frame = growth.merge(labels, on="market_id").merge(markets, on="market_id", how="left")
    frame = frame[frame["excluded_reason"].isna() & (frame["reviews_w1"] >= MIN_REVIEWS) & (frame["products_w1_x"] > 0)]
    frame = frame.copy()
    # Growth W0->W1, shrunk and relative to the G2-wide ratio (section B of HANDOFF_MODELS.md).
    ratio = growth["reviews_w1"].sum() / growth["reviews_w0"].sum()
    frame["growth_w1"] = np.log((frame["reviews_w1"] + SHRINK * ratio) / (frame["reviews_w0"] + SHRINK)) - np.log(ratio)
    frame["log_reviews_w1"] = np.log(frame["reviews_w1"])
    frame["new_product_share_w1"] = frame["new_products_w1"] / frame["products_w1_x"]
    frame["early_rounds_per_product"] = frame["rounds_feature"] / frame["products_w1_x"]
    frame["log_parent_exits"] = np.log1p(frame["parent_exits"])
    frame["label"] = np.log1p(100.0 * frame["rounds_label"] / frame["products_w1_x"])
    frame["parent_group"] = frame["parent_key"]
    return frame.reset_index(drop=True)


def ridge_fit(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    gram = x.T @ x + LAMBDA * np.eye(x.shape[1])
    return np.linalg.solve(gram, x.T @ (y - y.mean()))


def grouped_oof(x: np.ndarray, y: np.ndarray, groups: np.ndarray) -> np.ndarray:
    rng = np.random.default_rng(0)
    unique = np.unique(groups)
    fold_of = dict(zip(unique, rng.permutation(len(unique)) % FOLDS, strict=True))
    fold = np.array([fold_of[g] for g in groups])
    pred = np.zeros_like(y, dtype=float)
    for k in range(FOLDS):
        train, test = fold != k, fold == k
        mean, std = x[train].mean(0), x[train].std(0)
        xt, xs = (x[train] - mean) / std, (x[test] - mean) / std
        pred[test] = xs @ ridge_fit(xt, y[train]) + y[train].mean()
    return pred


def main() -> None:
    frame = build_frame()
    z = zscore(frame[FEATURES])
    frame["hand_score"] = z["growth_w1"] + (z["new_product_share_w1"] + z["early_rounds_per_product"]) / 2 + z["log_parent_exits"]
    x, y = frame[FEATURES].to_numpy(float), frame["label"].to_numpy(float)
    frame["oof_prediction"] = grouped_oof(x, y, frame["parent_group"].to_numpy())
    coef = pd.Series(ridge_fit(z.to_numpy(), y), index=FEATURES)
    hand_rho = spearman(frame["hand_score"], frame["label"])
    oof_rho = spearman(frame["oof_prediction"], frame["label"])
    single = {f: spearman(frame[f], frame["label"]) for f in FEATURES}
    no_rounds = [f for f in FEATURES if f != "early_rounds_per_product"]
    oof_nr = grouped_oof(frame[no_rounds].to_numpy(float), y, frame["parent_group"].to_numpy())
    oof_nr_rho = spearman(pd.Series(oof_nr), frame["label"])
    hand_nr = z["growth_w1"] + z["new_product_share_w1"] + z["log_parent_exits"]
    hand_nr_rho = spearman(hand_nr, frame["label"])
    keep = ["market_id", "parent_key", "products_w1_x", "reviews_w1", *FEATURES, "rounds_label", "label", "hand_score", "oof_prediction"]
    frame[keep].rename(columns={"products_w1_x": "products_w1"}).to_csv(OUT / "backtest.csv", index=False)
    lines = [
        "# Backtest with a proxy label (model A)", "",
        f"Sample: {len(frame)} non-excluded leaf markets with >= {MIN_REVIEWS:.0f} weighted G2 reviews in W1 "
        f"(2023-10..2024-09) and >= 1 active product; {frame['parent_group'].nunique()} parent groups.",
        "Label: log1p(100 x early-stage rounds (pre_seed, seed, angel, series_a) announced 2024-10-01..2026-09-30 "
        "among the market's W1-active vendors / W1-active products). Crunchbase via vendor_company -> COMPANY_FUNDING.CB_UUID.",
        "Features (as of 2024-09-30): growth W0->W1 (shrunk 20 reviews, relative to G2-wide ratio), log reviews W1, "
        "new-product share W1, early rounds 2022-10..2024-09 per product, log1p parent-level exits before 2024-10.",
        "Deviation from the handoff: features use W0->W1, not W1->W2, because W2 starts 2024-10-01 and would overlap the label window. "
        "Top-3 share was not queried, so it is absent.", "",
        "## Results (Spearman with the label)", "",
        f"- Hand-weighted equal-weight score (pull = growth; emerging = mean of new-product share and early rounds; exit = parent exits): {hand_rho:.3f}",
        f"- Ridge (lambda 1.0), 5-fold CV grouped by parent_id, out-of-fold: {oof_rho:.3f}",
        f"- Same two without the lagged early-rounds feature: hand {hand_nr_rho:.3f}, ridge OOF {oof_nr_rho:.3f}", "",
        "Single features: " + "; ".join(f"{k} {v:.3f}" for k, v in single.items()), "",
        "## Ridge coefficients (standardised features, refit on all data; label units = log1p scale)", "",
        "| feature | coefficient |", "|---|---|",
        *[f"| {k} | {v:.3f} |" for k, v in coef.items()], "",
        "Our hand weights are equal (growth 1, emerging 1 split over two features, exit 1). Compare the signs and sizes above: "
        "a large early-rounds coefficient means the data mostly rewards persistence of venture activity, not the demand signals.", "",
        "## Caveats", "",
        "- The label is a proxy for a good market, not a measurement of it.",
        "- One label window only: no true out-of-time replication; CV is across parent groups, not across time.",
        "- Venture activity is reflexive: lagged rounds predict future rounds, and our score contains an early-rounds term, so part of the fit is circular.",
        "- Crunchbase coverage is partial and uneven by market; unmatched vendors count as zero rounds. Rounds are credited to every market of a vendor (no 1/k split).",
        "- Parent exits are counted at parent level and repeated for sibling leaves; the vendor set is fixed to W1-active products.",
        "- Markets with few products give noisy rates (small denominators).",
    ]
    (OUT / "backtest.md").write_text("\n".join(lines) + "\n")
    print("n", len(frame), "hand", round(hand_rho, 3), "oof", round(oof_rho, 3), "hand_nr", round(hand_nr_rho, 3), "oof_nr", round(oof_nr_rho, 3))
    print(coef.round(3).to_dict())


if __name__ == "__main__":
    main()
