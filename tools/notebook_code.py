"""Code cells of walkthrough.ipynb; they read output/ only and never query the warehouse."""

SETUP = """import os
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path.cwd() if (Path.cwd() / "pipeline").exists() else Path.cwd().parent
root = Path(os.environ.get("PIPELINE_OUTPUT_DIR", "output"))
root = root if root.is_absolute() else ROOT / root
print(f"Outputs read from {root}")

def read(relative):
    path = root / relative
    if path.exists():
        return pd.read_csv(path)
    print(f"{relative} not found in this run; this section is skipped.")
    return None

BLUE, GREY, RED = "#4c72b0", "#b8b8b8", "#c44e52"
ranking = read("model/ranking.csv")"""

ANSWER = """if ranking is not None:
    for _, row in ranking.head(5).iterrows():
        whitespace = f"top 3 vendors hold {row['top3_share']:.0%} of reviews" if pd.notna(row["top3_share"]) else "vendor shares unknown"
        print(f"{row['rank']:>2}. {row['market_name']} ({row['parent_name']}): driven by {row['main_driver']}; "
              f"{whitespace}; in the top 15 in {row['p_top15']:.0%} of refits")
    stable = int((ranking.head(15)["p_top15"] >= 0.8).sum())
    print(f"\\n{stable} of the top 15 stay in the top 15 in at least 80% of refits.")"""

GATE_FUNNEL = """scored = read("foundation/gates.csv")
if scored is not None:
    scored = scored[scored["excluded_reason"].isna()]
    steps, keep = [("After excluding Other / Services", len(scored))], pd.Series(True, index=scored.index)
    labels = {"G1": "G1 products", "G2": "G2 reviews", "G3": "G3 business buyers", "G4": "G4 software vendors"}
    for gate, label in labels.items():
        keep &= scored[f"gate_{gate}"].ne("fail")
        steps.append((f"+ {label}", int(keep.sum())))
    figure, axis = plt.subplots(figsize=(8, 3.2))
    bars = axis.barh([s for s, _ in steps][::-1], [n for _, n in steps][::-1], color=BLUE)
    axis.bar_label(bars, padding=3, fontsize=8)
    axis.set_xlabel("markets remaining")
    axis.set_title("Scope gates: from 1,946 markets to the ones we can measure")
    figure.tight_layout()
    plt.show()"""

WEIGHTS = """weights = read("model/weights.csv")
if weights is not None:
    weights = weights.sort_values("weight")
    error = np.array([weights["weight"] - weights["bootstrap_p5"], weights["bootstrap_p95"] - weights["weight"]])
    figure, axis = plt.subplots(figsize=(8, 3.4))
    axis.barh(weights["meaning"], weights["weight"], xerr=error, color=BLUE, capsize=3)
    axis.axvline(0, color="black", linewidth=0.8)
    axis.set_xlabel("learned weight (standardised signal), with 90% bootstrap interval")
    axis.set_title("What preceded early-stage funding")
    figure.tight_layout()
    plt.show()"""

BACKTEST = """backtest = read("review/backtest.csv")
if backtest is not None:
    rank_corr = backtest["label"].rank().corr(backtest["oof_prediction"].rank())
    figure, axis = plt.subplots(figsize=(5.5, 4.5))
    axis.scatter(backtest["oof_prediction"], backtest["label"], s=8, alpha=0.5, color=BLUE)
    axis.set_xlabel("prediction on markets the model did not see")
    axis.set_ylabel("actual early-stage rounds per product (log scale)")
    axis.set_title(f"Held-out prediction vs outcome (rank correlation {rank_corr:.2f})")
    figure.tight_layout()
    plt.show()"""

GROWTH = """forecast = read("review/demand_forecast.csv")
if forecast is not None:
    # Spearman rank correlations between consecutive years, from output/review/demand_forecast.md
    persistence = {"year 1 vs year 2": -0.115, "year 2 vs year 3": -0.162, "year 1 vs year 3": -0.125}
    figure, axis = plt.subplots(figsize=(6, 4.5))
    others = forecast[~forecast["in_top15_today"]]
    top = forecast[forecast["in_top15_today"]]
    axis.scatter(others["growth_y2_actual"], others["growth_y3_actual"], s=8, alpha=0.4, color=GREY, label="other markets")
    axis.scatter(top["growth_y2_actual"], top["growth_y3_actual"], s=30, color=RED, label="today's top 15")
    axis.set_xlabel("review growth, year 2")
    axis.set_ylabel("review growth, year 3")
    axis.set_title("Fast growers do not stay fast growers")
    axis.legend()
    figure.tight_layout()
    plt.show()
    print("Rank correlation of growth between years: " + "; ".join(f"{k} {v:+.2f}" for k, v in persistence.items()))"""

STABILITY = """if ranking is not None:
    top25 = ranking.head(25).iloc[::-1]
    figure, axis = plt.subplots(figsize=(8, 6))
    bars = axis.barh(top25["market_name"], top25["p_top15"] * 100, color=BLUE)
    axis.bar_label(bars, fmt="%.0f%%", padding=3, fontsize=8)
    axis.set_xlim(0, 110)
    axis.set_xlabel("share of 1,000 refits in which the market is in the top 15")
    axis.set_title("How stable is each market's place?")
    figure.tight_layout()
    plt.show()"""

SCORES = """if ranking is not None:
    figure, axis = plt.subplots(figsize=(8, 3.2))
    colors = [RED if rank <= 15 else GREY for rank in ranking["rank"]]
    axis.bar(ranking["rank"], ranking["model_score"], color=colors, width=1.0)
    axis.set_xlabel("rank (1 = best)")
    axis.set_ylabel("model score")
    axis.set_title("Model scores of the 770 ranked markets; top 15 highlighted")
    figure.tight_layout()
    plt.show()"""

SHORTLIST = """if ranking is not None:
    shortlist = ranking.head(15).rename(columns={
        "rank": "Rank", "market_name": "Market", "parent_name": "Parent", "model_score": "Model score",
        "p_top15": "Stable in refits", "main_driver": "Main driver", "top3_share": "Top-3 vendor share",
        "early_rounds_per_product": "Early rounds per product", "reviews_w3": "Reviews last year"})
    columns = ["Rank", "Market", "Parent", "Model score", "Stable in refits", "Main driver", "Top-3 vendor share",
               "Early rounds per product", "Reviews last year"]
    display(shortlist[columns].round(2).style.hide(axis="index").format({"Stable in refits": "{:.0%}", "Top-3 vendor share": "{:.0%}"}))"""

WHO_TO_CALL = """vendors = read("signals/company_vendors.csv")
if ranking is not None and vendors is not None:
    vendors["market_id"] = vendors["market_id"].astype(str)
    for _, market in ranking.head(3).iterrows():
        picked = vendors[vendors["market_id"] == str(market["market_id"])].sort_values("headcount_added_365d", ascending=False).head(3)
        print(f"{market['market_name']}")
        for _, vendor in picked.iterrows():
            print(f"  - {vendor['vendor_name']}: stage {vendor['stage']}, headcount {vendor['headcount']:.0f}, "
                  f"last funded {vendor['last_funding_date']}")"""

QUERY_FACTS = """log_path = ROOT / "logs" / "query_log.csv"
if log_path.exists():
    query_log = pd.read_csv(log_path)
    print(f"Warehouse queries: {len(query_log)}, largest result {query_log['rows'].max():,} rows (market-level aggregates).")
    display(query_log.groupby("agent").agg(queries=("status", "size"), rows=("rows", "sum")).sort_values("queries", ascending=False))
else:
    print("logs/query_log.csv not found.")"""


# ---------------------------------------------------------------------------------------
# Walkthrough extension: showing the work (data, preparation, gates, model, validation)
# ---------------------------------------------------------------------------------------

HELPERS = """import sys

sys.path.insert(0, str(ROOT))
from pipeline import config
from pipeline.guard import GuardError, check_sql

def spearman(left, right):
    # Rank both series, then take the Pearson correlation of the ranks (no scipy needed).
    return float(np.corrcoef(pd.Series(left).rank(), pd.Series(right).rank())[0, 1])"""

SOURCE_TABLE = """sources = pd.DataFrame([
    ("G2", "PRODUCT, VENDOR", "What is sold and by whom; the vendor website is the join key"),
    ("G2", "CATEGORY, CATEGORY_PRODUCT", "The category tree; a product can sit in several categories"),
    ("G2", "REVIEW_V5", "About a million buyer reviews: date, source, buyer segment"),
    ("Harmonic marts", "COMPANY_DATA, COMPANY_IDENTIFIERS", "Company stage, headcount; identifiers map a web domain to a company"),
    ("Harmonic marts", "COMPANY_FUNDING", "Funding rounds per company"),
    ("Crunchbase", "FUNDING_ROUNDS, ACQUISITIONS", "Round dates and types, and exits, by Crunchbase id"),
    ("Revelio", "COMPANY_REF, GROWTH_METRICS", "Workforce data; explored, not used (2026 snapshot, would leak)"),
], columns=["Source", "Tables", "What it gives us"])
used = {name: config.TABLES[name] for name in ["G2_PRODUCT", "G2_VENDOR", "G2_CATEGORY", "G2_CATEGORY_PRODUCT", "G2_REVIEW",
                                              "COMPANY_DATA", "COMPANY_IDENTIFIERS", "COMPANY_FUNDING",
                                              "CB_FUNDING_ROUNDS", "CB_ACQUISITIONS", "RV_COMPANY_REF"]}
print("Fully qualified tables used (from pipeline/config.py):")
for name, qualified in used.items():
    print(f"  {name:<22} {qualified}")
display(sources.style.hide(axis="index"))"""

FLOW = """from matplotlib.patches import FancyBboxPatch

# Numbers come from the outputs, so the diagram always matches the run it describes.
markets_table = read("foundation/markets.csv")
scored_table = read("foundation/gates.csv")
ranking_table = read("model/ranking.csv")
backtest_table = read("review/backtest.csv")
n_leaves = len(markets_table) if markets_table is not None else 0
n_markets = int(markets_table["excluded_reason"].isna().sum()) if markets_table is not None else 0
gate_columns = ["gate_G1", "gate_G2", "gate_G3", "gate_G4"]
n_scope = int((scored_table[gate_columns] == "pass").all(axis=1).sum()) if scored_table is not None else 0
n_ranked = len(ranking_table) if ranking_table is not None else 0
n_stable = int((ranking_table.head(15)["p_top15"] >= 0.8).sum()) if ranking_table is not None else 0
n_train = len(backtest_table) if backtest_table is not None else 0
oof_rho = spearman(backtest_table["oof_prediction"], backtest_table["label"]) if backtest_table is not None else float("nan")

PHASES = {  # fill, edge
    "data": ("#eef1f5", "#8a97a8"), "prepare": ("#dce9f7", "#3b6ea8"),
    "learn": ("#fce8d2", "#c0762b"), "result": ("#ddf1e1", "#3c8b4f"),
}

def box(axis, x, y, width, height, phase, title, detail):
    fill, edge = PHASES[phase]
    axis.add_patch(FancyBboxPatch((x, y), width, height, boxstyle="round,pad=0.04,rounding_size=0.12",
                                  fc=fill, ec=edge, lw=1.4))
    axis.text(x + width / 2, y + height - 0.28, title, ha="center", va="top", fontsize=10.5, weight="bold", color="#222222")
    axis.text(x + width / 2, y + height - 0.68, detail, ha="center", va="top", fontsize=8.8, color="#333333", linespacing=1.35)

def arrow(axis, start, end):
    axis.annotate("", xy=end, xytext=start, arrowprops={"arrowstyle": "-|>", "color": "#555555", "lw": 1.2})

figure, axis = plt.subplots(figsize=(15, 5.4))
axis.set_xlim(0, 17)
axis.set_ylim(0, 5.6)
axis.axis("off")

sources = [
    ("G2", "categories, reviews"),
    ("Harmonic", "companies, headcount"),
    ("Crunchbase", "funding rounds, exits"),
    ("Revelio", "workforce: not used\\n(2026 snapshot)"),
]
for i, (title, detail) in enumerate(sources):
    y = 4.05 - i * 1.15
    box(axis, 0.2, y, 2.4, 0.95, "data", title, detail)
    arrow(axis, (2.65, y + 0.47), (3.15, 2.75))

stages = [
    (3.2, "prepare", "Market table", f"{n_leaves:,} G2 leaf categories\\n{n_markets:,} after removing\\n'Other' and services\\nreviews split 1/k\\nvendor-invited removed"),
    (5.95, "prepare", "Scope gates", f"G1 10+ products\\nG2 100+ reviews\\nG3 business buyers\\nG4 software vendors\\n= {n_scope:,} markets"),
    (8.7, "learn", "Ridge model", f"{n_train:,} markets as of\\nSep 2024 -> early-stage\\nrounds over 2 years\\nheld-out categories:\\nrank corr. {oof_rho:.2f}"),
    (11.45, "result", "Ranking today", f"same model on\\ntoday's signals\\n{n_ranked:,} markets ranked\\nwhitespace + who to call"),
    (14.2, "result", "Verification", f"1,000 bootstrap refits:\\n{n_stable} of top 15 stable\\ntime series: growth\\ndoes not persist"),
]
for i, (x, phase, title, detail) in enumerate(stages):
    box(axis, x, 1.45, 2.3, 2.6, phase, title, detail)
    if i < len(stages) - 1:
        arrow(axis, (x + 2.36, 2.75), (stages[i + 1][0] - 0.06, 2.75))

for x, label, phase in [(1.4, "DATA", "data"), (5.65, "PREPARE", "prepare"), (9.97, "LEARN", "learn"), (14.1, "RESULT", "result")]:
    axis.text(x, 5.35, label, ha="center", fontsize=10, weight="bold", color=PHASES[phase][1])
axis.set_title("From warehouse tables to a ranked shortlist", fontsize=13, weight="bold", pad=4)
plt.show()"""

GUARD_DEMO = """cases = {
    "unfiltered SELECT on COMPANY_DATA": "SELECT * FROM TELESCOPE_PROD.MARTS.COMPANY_DATA",
    "aggregated, filtered query": "SELECT STAGE, COUNT(*) AS companies FROM TELESCOPE_PROD.MARTS.COMPANY_DATA WHERE FOUNDING_DATE >= '2020-01-01' GROUP BY STAGE",
}
for label, sql in cases.items():
    try:
        check_sql(sql)
        print(f"ACCEPTED  {label}")
    except GuardError as error:
        print(f"REJECTED  {label}\\n          reason: {error}")"""

QUERY_LOG = """log_path = ROOT / "logs" / "query_log.csv"
if log_path.exists():
    query_log = pd.read_csv(log_path)
    errors = int((query_log["status"] != "ok").sum())
    print(f"{len(query_log)} warehouse queries, {errors} errors, largest result {query_log['rows'].max():,} rows.")
    display(query_log.groupby("agent").agg(queries=("status", "size"), rows=("rows", "sum")).sort_values("queries", ascending=False))
else:
    print("logs/query_log.csv not found; this section is skipped.")"""

SQL_LEAVES = """# A leaf is a category with products and no child categories; PARENTRY is an id path.
show_sql("sql/foundation/leaves.sql", "SELECT", "AS excluded_reason", 12)"""

SQL_REVIEWS = """# The 1/k split, then the filter that removes seller-invited reviews.
show_sql("sql/foundation/market_reviews.sql", "product_leaves AS", "market_reviews AS", 10)
print()
show_sql("sql/foundation/market_reviews.sql", "WHERE NOT (COALESCE", "'%on behalf of seller%')", 4)
print()
print("Time windows (pipeline/config.py):")
print("  recent (W3):", config.RECENT[0], "to", config.RECENT[1])
print("  prior  (W2):", config.PRIOR[0], "to", config.PRIOR[1])
print("  last 24 months:", config.LAST24[0], "to", config.LAST24[1])"""

SQL_VENDOR = """# Normalise the web domain, then keep one company per product.
show_sql("sql/foundation/vendor_company.sql", "REGEXP_REPLACE(", "AS domain", 8)
print()
show_sql("sql/foundation/vendor_company.sql", "QUALIFY ROW_NUMBER", ") = 1", 6)"""

MARKETS = """markets = read("foundation/markets.csv")
if markets is not None:
    print(f"Market table: {markets.shape[0]:,} rows x {markets.shape[1]} columns (one row per G2 leaf category)")
    display(markets[["market_name", "parent_name", "excluded_reason", "n_products_last24", "n_reviews_last24", "coverage"]].head(6))
    display(markets[["n_products_last24", "n_reviews_last24", "coverage"]].describe().round(2))"""

THRESHOLDS = """thresholds = {
    "G1 minimum active products": config.GATE_MIN_PRODUCTS,
    "G2 minimum reviews in 24 months": config.GATE_MIN_REVIEWS_LAST24,
    "G3 maximum solo-buyer share": config.GATE_MAX_SOLO_SHARE,
    "G3 minimum B2B vendor share": config.GATE_MIN_B2B_VENDOR_SHARE,
    "G4 minimum software vendor share": config.GATE_MIN_SOFTWARE_VENDOR_SHARE,
    "vendor gates need match coverage of at least": config.GATE_MIN_COVERAGE_FOR_VENDOR_GATES,
}
for name, value in thresholds.items():
    print(f"{name:<46} {value}")"""

GATE_SOURCE = """# The rules themselves: two numeric tests, then share-based tests that skip when vendor coverage is thin.
source = inspect.getsource(__import__("pipeline.scoring", fromlist=["x"])._gate_outcomes)
print("\\n".join(source.splitlines()[:30]))"""

NEAR_MISSES = """if scored is not None:
    pool = scored[scored["excluded_reason"].isna()]
    for gate in ["G1", "G2", "G3", "G4"]:
        failed = pool[pool[f"gate_{gate}"] == "fail"].nlargest(3, "n_reviews_last24")
        print(f"Largest markets removed by {gate} ({int((pool[f'gate_{gate}'] == 'fail').sum())} fail in total):")
        display(failed[["market_name", "parent_name", "n_products_last24", "n_reviews_last24"]].round(0).style.hide(axis="index"))"""

RIDGE_LOAD = """FEATURES = ["growth_w1", "log_reviews_w1", "new_product_share_w1", "early_rounds_per_product", "log_parent_exits"]
backtest = read("review/backtest.csv")
if backtest is not None:
    print(f"Training table: {len(backtest)} markets, features as of Sep 2024, label = early-stage rounds per product to Sep 2026")
    display(backtest[["market_id", "parent_key", *FEATURES, "label"]].head(5).round(3))"""

RIDGE_FIT = """LAMBDA = 1.0

def ridge_fit(x, y):
    # Closed form: beta = (X'X + lambda I)^-1 X'y; the penalty lambda I shrinks the weights toward 0.
    return np.linalg.solve(x.T @ x + LAMBDA * np.eye(x.shape[1]), x.T @ (y - y.mean()))

if backtest is not None:
    features = backtest[FEATURES].to_numpy(float)
    label = backtest["label"].to_numpy(float)
    # Standardise so the weights are comparable: one unit = one standard deviation of the signal.
    standardised = (features - features.mean(0)) / features.std(0)
    coefficients = pd.Series(ridge_fit(standardised, label), index=FEATURES)
    print("Ridge coefficients (all 905 markets):")
    print(coefficients.round(3).to_string())"""

CV_CODE = """FOLDS = 5

def grouped_folds(groups, seed=0):
    # Whole parent categories go to one fold: sibling categories share vendors, so a random split
    # would let the model see near-copies of the test markets (Roberts et al., 2017).
    unique = np.unique(groups)
    assignment = dict(zip(unique, np.random.default_rng(seed).permutation(len(unique)) % FOLDS))
    return np.array([assignment[g] for g in groups])

if backtest is not None:
    folds = grouped_folds(backtest["parent_key"].to_numpy())
    out_of_fold = np.zeros(len(label))
    for k in range(FOLDS):
        train, test = folds != k, folds == k
        mean, std = features[train].mean(0), features[train].std(0)  # scaling learned on train only
        beta = ridge_fit((features[train] - mean) / std, label[train])
        out_of_fold[test] = ((features[test] - mean) / std) @ beta + label[train].mean()
    rho = spearman(out_of_fold, label)
    stored = spearman(backtest["oof_prediction"], label)
    print(f"Out-of-fold rank correlation (inline): {rho:.3f}")
    print(f"Stored in review/backtest.py output:    {stored:.3f}")"""

OOF_SCATTER = """if backtest is not None:
    figure, axis = plt.subplots(figsize=(5.5, 4.5))
    axis.scatter(out_of_fold, label, s=8, alpha=0.5, color=BLUE)
    axis.set_xlabel("prediction on markets the model did not see")
    axis.set_ylabel("actual early-stage rounds per product (log scale)")
    axis.set_title(f"Held-out prediction vs outcome (rank correlation {rho:.2f})")
    figure.tight_layout()
    plt.show()"""

GROWTH_CALC = """history = read("review/review_growth_history.csv")
if history is not None:
    history = history[history["excluded_reason"].isna()].fillna({c: 0 for c in history.columns if c.startswith(("reviews", "products"))})
    stable = history[(history[["reviews_w0", "reviews_w1", "reviews_w2"]] >= 50).all(axis=1)].copy()

    def relative_growth(data, year, shrinkage=20.0):
        # Shrink small counts toward the G2-wide ratio, then subtract G2's own growth (the market tide).
        current, previous = data[f"reviews_w{year}"], data[f"reviews_w{year - 1}"]
        g2_ratio = current.sum() / previous.sum()
        return np.log((current + shrinkage * g2_ratio) / (previous + shrinkage)) - np.log(g2_ratio)

    for year in (1, 2, 3):
        stable[f"g{year}"] = relative_growth(stable, year)
    print(f"{len(stable)} markets with at least 50 reviews in each of the first three windows")
    print(f"year 1 vs year 2 (share a window): {spearman(stable['g1'], stable['g2']):+.3f}")
    print(f"year 2 vs year 3 (share a window): {spearman(stable['g2'], stable['g3']):+.3f}")
    print(f"year 1 vs year 3 (no shared window, the fair test): {spearman(stable['g1'], stable['g3']):+.3f}")"""

GROWTH_PLOT = """forecast = read("review/demand_forecast.csv")
if history is not None and forecast is not None:
    flagged = stable.join(forecast.set_index("market_id")[["in_top15_today"]], on="market_id").fillna({"in_top15_today": False})
    top = flagged[flagged["in_top15_today"].astype(bool)]
    others = flagged[~flagged["in_top15_today"].astype(bool)]
    figure, axis = plt.subplots(figsize=(6, 4.5))
    axis.scatter(others["g2"], others["g3"], s=8, alpha=0.4, color=GREY, label="other markets")
    axis.scatter(top["g2"], top["g3"], s=30, color=RED, label="today's top 15")
    axis.set_xlabel("relative review growth, year 2")
    axis.set_ylabel("relative review growth, year 3")
    axis.set_title("Fast growers do not stay fast growers")
    axis.legend()
    figure.tight_layout()
    plt.show()"""

CURRENT_SQL = """show_sql("sql/model/current_features.sql", "Signals:", "Rejected:", 8)"""

STABILITY_PRINT = """if ranking is not None:
    stable_count = int((ranking.head(15)["p_top15"] >= 0.8).sum())
    print(f"{stable_count} of the top 15 are in the top 15 in at least 80% of the 1,000 refits.")"""
