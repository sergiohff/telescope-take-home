"""Deterministic synthetic output tree for tests: tests/fixtures/.

    uv run python -m tests.make_fixtures

Markets 1001-1014 are hand-built edge cases (see CASES); the rest are random but seeded.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd

FIXTURE_ROOT = Path(__file__).parent / "fixtures"
SEED = 20261128

MARKET_NAMES: tuple[str, ...] = (
    "Revenue Intelligence", "Procurement Orchestration", "Clinical Trial Management",
    "Construction Estimating", "Freight Audit", "Cap Table Management", "Data Observability",
    "Feature Flags", "Field Service Scheduling", "Contract Lifecycle Management",
    "Lab Information Management", "Rebate Management", "Fleet Telematics", "Grant Management",
    "Board Portal", "Carbon Accounting", "Product Analytics", "Customer Success Platforms",
    "Employee Recognition", "Visitor Management", "API Security", "Secrets Management",
    "Vector Databases", "LLM Observability", "Dental Practice Management", "Legal Billing",
    "Restaurant Inventory", "Property Management", "Hotel Channel Managers", "E-Signature",
    "Sales Engagement", "Conversation Intelligence", "Subscription Billing",
    "Accounts Payable Automation", "Expense Management", "Treasury Management",
    "Warehouse Management", "Route Optimization", "Quality Management", "Shift Scheduling",
    "Background Screening", "Learning Experience Platforms", "Survey Software",
    "Digital Asset Management", "Headless CMS", "Session Replay", "Load Testing",
    "Incident Management", "Cloud Cost Management", "Identity Governance",
    "Email Security", "Penetration Testing Platforms", "Data Clean Rooms", "Reverse ETL",
)
EXCLUDED: tuple[tuple[str, str], ...] = (
    ("Other Sales Software", "other"), ("Other HR Software", "other"),
    ("Other Security Software", "other"), ("Implementation Partners", "services"),
    ("Staffing Agencies", "services"), ("Translation Providers", "services"),
)
STAGES: tuple[str, ...] = ("Pre-Seed", "Seed", "Series A", "Series B", "Series C")
SYLLABLES: tuple[str, ...] = ("nor", "vex", "ly", "qua", "tra", "zen", "lum", "dar", "io",
                              "ka", "mi", "sol", "ver", "ox", "pa", "ri")

# Hand-built cases: overrides on markets.csv fields and signal values.
CASES: dict[str, dict[str, float]] = {
    "1001": {"P1_review_growth_rel": 2.6, "P2_buyer_breadth_growth_rel": 2.1,
             "P3_vendor_traffic_growth": 0.95, "W_top3_share": 0.11, "W_leader_rating_decay": 0.42,
             "W_leader_direction_no": 0.36, "W_leader_net_switch_out": 0.27,
             "E1_young_vendor_share": 0.72, "E2_new_product_share": 0.52,
             "E3_early_rounds_per_product": 0.45, "T1_young_headcount_growth": 0.75,
             "T2_young_eng_growth": 0.85, "L1_prior_exit_share": 0.45,
             "L2_same_space_leader_share": 0.33, "B1_mid_ent_share": 0.82,
             "X1_exit_rate": 0.36, "X2_exit_multiple": 9.0, "X3_distinct_acquirers": 30},
    "1002": {"W_top3_share": 0.82, "W_leader_rating_decay": 0.55, "W_leader_direction_no": 0.41,
             "W_leader_net_switch_out": 0.31},
    "1003": {"W_top3_share": 0.13, "W_leader_rating_decay": -0.2, "W_leader_direction_no": 0.04,
             "W_leader_net_switch_out": -0.15},
    "1004": {"X1_exit_rate": np.nan, "X2_exit_multiple": np.nan, "X3_distinct_acquirers": np.nan},
    "1005": {"n_products_last24": 6, "P1_review_growth_rel": 1.0},
    "1006": {"n_reviews_last24": 90, "P1_review_growth_rel": 1.1},
    "1007": {"n_products_last24": 12, "n_reviews_last24": 60, "P1_review_growth_rel": 1.9},
    "1008": {"n_products_last24": 7, "n_reviews_last24": 40, "P1_review_growth_rel": 1.7},
    "1009": {"G3_solo_share": 0.35},
    "1010": {"G3_b2b_vendor_share": 0.4, "coverage": 0.8},
    "1011": {"G3_b2b_vendor_share": 0.3, "coverage": 0.4},
    "1012": {"G4_software_vendor_share": 0.4, "coverage": 0.7},
    "1013": {"P1_review_growth_rel": 0.7},
    "1014": {"G4_software_vendor_share": 0.3, "coverage": 0.35},
}
MARKET_FIELDS = ("n_products_last24", "n_reviews_last24", "coverage")
EXIT_SIGNALS = ("X1_exit_rate", "X2_exit_multiple", "X3_distinct_acquirers")
OWNER_SIGNALS: dict[str, tuple[str, ...]] = {
    "demand": ("P1_review_growth_rel", "P2_buyer_breadth_growth_rel", "W_top3_share", "W_hhi",
               "W_leader_rating_decay", "W_leader_direction_no", "W_leader_net_switch_out",
               "A_greenfield_switch_share", "A_switch_to_young_share", "E2_new_product_share",
               "B1_mid_ent_share", "G3_solo_share"),
    "company": ("P3_vendor_traffic_growth", "E1_young_vendor_share", "T1_young_headcount_growth",
                "T2_young_eng_growth", "L1_prior_exit_share", "G3_b2b_vendor_share",
                "G4_software_vendor_share"),
    "capital": ("E3_early_rounds_per_product", "L2_same_space_leader_share", *EXIT_SIGNALS),
    "revelio": ("T3_young_churn",),
}
YOUNG_VENDOR_SIGNALS = ("P3_vendor_traffic_growth", "T1_young_headcount_growth",
                        "T2_young_eng_growth", "L1_prior_exit_share",
                        "L2_same_space_leader_share")


def _random_signal(rng: np.random.Generator, signal_id: str) -> float:
    ranges: dict[str, tuple[float, float]] = {
        "P1_review_growth_rel": (0.95, 2.2), "P2_buyer_breadth_growth_rel": (0.8, 1.9),
        "P3_vendor_traffic_growth": (-0.20, 0.70), "W_top3_share": (0.2, 0.85),
        "W_leader_rating_decay": (-0.25, 0.35), "W_leader_direction_no": (0.02, 0.3),
        "W_leader_net_switch_out": (-0.2, 0.25), "A_greenfield_switch_share": (0.05, 0.5),
        "A_switch_to_young_share": (0.02, 0.4), "E1_young_vendor_share": (0.1, 0.65),
        "E2_new_product_share": (0.05, 0.45), "E3_early_rounds_per_product": (0.0, 0.35),
        "T1_young_headcount_growth": (-0.10, 0.60), "T2_young_eng_growth": (-0.15, 0.70),
        "T3_young_churn": (0.08, 0.3), "L1_prior_exit_share": (0.0, 0.35),
        "L2_same_space_leader_share": (0.0, 0.25), "B1_mid_ent_share": (0.3, 0.8),
        "G3_solo_share": (0.01, 0.15), "G3_b2b_vendor_share": (0.65, 0.97),
        "G4_software_vendor_share": (0.65, 1.0), "X1_exit_rate": (0.02, 0.3),
        "X2_exit_multiple": (1.0, 7.0), "X3_distinct_acquirers": (1, 25),
    }
    if signal_id == "W_hhi":
        return float(rng.uniform(0.03, 0.4))
    low, high = ranges[signal_id]
    value = float(rng.uniform(low, high))
    return round(value) if signal_id == "X3_distinct_acquirers" else round(value, 4)


def build_markets(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    names = list(MARKET_NAMES) + [name for name, _ in EXCLUDED]
    for index, name in enumerate(names):
        market_id = str(1001 + index)
        # Edge-case markets get their own parent so parent-level exit values stay theirs.
        parent_number = index if index < 14 else 14 + (index - 14) % 8
        reason = dict(EXCLUDED).get(name, "")
        row = {"market_id": market_id, "market_name": name,
               "parent_id": str(201 + parent_number),
               "parent_name": f"{name.split()[0]} Software" if index < 14
               else f"Category Group {parent_number - 13}",
               "top_level_name": ("Sales" if index % 3 == 0 else
                                  "Operations" if index % 3 == 1 else "IT"),
               "excluded_reason": reason,
               "n_products_last24": int(rng.integers(10, 80)),
               "n_reviews_last24": int(rng.integers(200, 5000)),
               "coverage": round(float(rng.uniform(0.55, 0.95)), 3),
               "first_review_date": f"20{int(rng.integers(12, 22))}-0{int(rng.integers(1, 9))}-15"}
        for field_name, value in CASES.get(market_id, {}).items():
            if field_name in MARKET_FIELDS:
                row[field_name] = value
        rows.append(row)
    return pd.DataFrame(rows)


def build_signals(rng: np.random.Generator, markets: pd.DataFrame) -> dict[str, pd.DataFrame]:
    parent_exits: dict[str, dict[str, float]] = {}
    for parent_id in markets["parent_id"].unique():
        parent_exits[parent_id] = {s: _random_signal(rng, s) for s in EXIT_SIGNALS}
    churn_rank = markets["n_reviews_last24"].rank(ascending=False)
    rows: dict[str, list[dict[str, object]]] = {owner: [] for owner in OWNER_SIGNALS}
    for position, market in markets.iterrows():
        market_id = market["market_id"]
        overrides = CASES.get(market_id, {})
        for owner, signal_ids in OWNER_SIGNALS.items():
            for signal_id in signal_ids:
                if signal_id in EXIT_SIGNALS:
                    value = parent_exits[market["parent_id"]][signal_id]
                else:
                    value = _random_signal(rng, signal_id)
                n_basis, note = int(rng.integers(5, 400)), ""
                if signal_id in YOUNG_VENDOR_SIGNALS and rng.random() < 0.08:
                    value, n_basis, note = np.nan, int(rng.integers(1, 5)), "n_basis < min_n"
                if signal_id == "T3_young_churn" and churn_rank[position] > 30:
                    value, note = np.nan, "outside the top 30 markets"
                if signal_id in overrides:
                    value = overrides[signal_id]
                    if np.isnan(value):
                        n_basis, note = 0, "no parent-level exits on record"
                rows[owner].append({"market_id": market_id, "signal_id": signal_id,
                                    "value": value, "n_basis": n_basis, "note": note})
    return {owner: pd.DataFrame(owner_rows) for owner, owner_rows in rows.items()}


def build_vendors(rng: np.random.Generator, markets: pd.DataFrame) -> pd.DataFrame:
    rows = []
    urn = 5000
    for market_id in markets.loc[markets["excluded_reason"] == "", "market_id"]:
        for _ in range(int(rng.integers(0, 8))):
            urn += 1
            name = "".join(rng.choice(SYLLABLES, size=3)).capitalize()
            headcount = int(rng.integers(10, 900))
            growth = float(rng.uniform(-0.1, 1.2))
            rows.append({
                "market_id": market_id, "vendor_name": name, "domain": f"{name.lower()}.com",
                "harmonic_urn": f"urn:harmonic:company:{urn}",
                "founded_year": int(rng.integers(2017, 2024)), "headcount": headcount,
                "headcount_added_365d": round(headcount * growth / (1 + growth)),
                "headcount_growth_365d": round(growth * 100, 1),
                "stage": str(rng.choice(STAGES)),
                "last_funding_date": f"20{int(rng.integers(23, 27))}-{int(rng.integers(1, 10)):02d}-01",
            })
    vendors = pd.DataFrame(rows)
    return vendors.sort_values(["market_id", "headcount_added_365d"], ascending=[True, False])


def write_fixtures(root: Path = FIXTURE_ROOT) -> Path:
    rng = np.random.default_rng(SEED)
    markets = build_markets(rng)
    signals = build_signals(rng, markets)
    vendors = build_vendors(rng, markets)
    (root / "foundation").mkdir(parents=True, exist_ok=True)
    (root / "signals").mkdir(parents=True, exist_ok=True)
    markets.to_csv(root / "foundation" / "markets.csv", index=False)
    pd.DataFrame([
        {"step": "G2 categories", "markets_remaining": 142},
        {"step": "leaf categories with products", "markets_remaining": len(markets)},
        {"step": "after exclusions", "markets_remaining": int((markets["excluded_reason"] == "").sum())},
    ]).to_csv(root / "foundation" / "funnel.csv", index=False)
    for owner, frame in signals.items():
        frame.to_csv(root / "signals" / f"{owner}.csv", index=False)
    vendors.to_csv(root / "signals" / "company_vendors.csv", index=False)
    meta = {"attribution_mode": "product_leaf_split", "snapshot_max_date": "2026-10-31",
            "recent": "2025-10-01..2026-09-30", "prior": "2024-10-01..2025-09-30",
            "gate_min_reviews_last24": 150, "source": "synthetic test fixtures"}
    (root / "run_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    return root


if __name__ == "__main__":
    print(f"wrote fixtures to {write_fixtures()}")
