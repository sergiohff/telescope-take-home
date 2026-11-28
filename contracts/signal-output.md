# Contract: signal output format (frozen)

> **Pre-clock design document, kept as history.** The scope gates and signal definitions here are still used; the pillar scoring and weights were replaced by the learned ranking (`review/model_ranking.py`, see README).

Every pillar agent writes exactly one file, `output/signals/<pillar>.csv`, in **long format**.
The long format lets agents add signals without breaking anyone else's columns.

## Columns
| Column | Type | Meaning |
|---|---|---|
| `market_id` | string | G2 leaf category id (from `output/foundation/markets.csv`) |
| `signal_id` | string | Exactly one id from the registry below |
| `value` | float or empty | The signal value. Empty means null (insufficient basis) |
| `n_basis` | int | What the value rests on (reviews, vendors, exits...), as named in the registry |
| `note` | string | Empty, or a short data caveat (e.g. "n_basis 3 < min_n") |

Rules:
- One row per (`market_id`, `signal_id`). Markets with a null value still get a row.
- Exit signals are computed at the parent level and repeated on every leaf of that parent.
- Each pillar also writes `output/signals/<pillar>_notes.md`. It holds:
  - the SQL files used
  - data problems found, with numbers
  - definitions that turned out not to fit the data (proposed changes go to the supervisor, never applied directly)

## Signal registry
Direction: `+` higher is better, `-` lower is better. Kind: `score` (ranked), `gate` (a gate
input only), `annotation` (shown, never ranked).

| signal_id | Pillar | Owner | Dir | Kind | n_basis | Definition |
|---|---|---|---|---|---|---|
| P1_review_growth_rel | pull | demand | + | score | reviews recent | (R_recent / R_prior) for the market ÷ the same ratio for all of G2 |
| P2_buyer_breadth_growth_rel | pull | demand | + | score | distinct buyer companies recent | Distinct reviewer companies, recent ÷ prior, divided by the G2-wide ratio |
| P3_vendor_traffic_growth | pull | company | + | score | young vendors | Median 365d web traffic % change of young vendors |
| W_top3_share | whitespace | demand | - | score | reviews last24 | Share of attributed last24 reviews held by the top 3 vendors |
| W_hhi | whitespace | demand | - | annotation | vendors | Sum of squared vendor review shares, last24 (shown only) |
| W_leader_rating_decay | whitespace | demand | + | score | incumbent reviews | Incumbents' mean stars, prior minus recent |
| W_leader_direction_no | whitespace | demand | + | score | incumbent reviews recent | Share of incumbents' recent reviews answering "No" on going in the right direction |
| W_leader_net_switch_out | whitespace | demand | + | score | incumbent reviews last24 | (switch-ins naming an incumbent as the previous product − incumbent reviews that switched in) ÷ incumbent reviews |
| A_greenfield_switch_share | whitespace | demand | + | annotation | switch reviews | Share of switch reviews whose previous solution is greenfield |
| A_switch_to_young_share | whitespace | demand | + | annotation | switch reviews | Share of switch reviews landing on a young vendor |
| E1_young_vendor_share | emerging | company | + | score | matched vendors | Young vendors ÷ matched vendors |
| E2_new_product_share | emerging | demand | + | score | active products | Products whose first review is in last24 ÷ products active in last24 |
| E3_early_rounds_per_product | emerging | capital | + | score | active products | Pre-seed to Series B rounds in last24 among the market's vendors ÷ active products |
| T1_young_headcount_growth | talent | company | + | score | young vendors | Median 365d headcount % change of young vendors |
| T2_young_eng_growth | talent | company | + | score | young vendors | Median 365d engineering headcount % change of young vendors |
| T3_young_churn | talent | revelio | - | annotation | young vendors | Median Revelio churn of young vendors (top 30 markets only) |
| L1_prior_exit_share | leadership | company | + | score | young vendors | Share of young vendors with a Prior Exit (or equivalent) leadership highlight |
| L2_same_space_leader_share | leadership | capital | + | score | young vendors | Share of young vendors with a current exec who previously worked at another vendor in the same market |
| B1_mid_ent_share | buyer | demand | + | score | reviews recent | Share of recent reviews from Mid-Market or Enterprise buyers |
| G3_solo_share | buyer | demand | - | gate | reviews recent | Share of recent reviews with company size "Myself Only" |
| G3_b2b_vendor_share | buyer | company | + | gate | matched vendors | Share of matched vendors with customer type B2B |
| G4_software_vendor_share | buyer | company | + | gate | matched vendors | Share of matched vendors with technology type in Software, Data Analytics or AI |
| X1_exit_rate | exit | capital | + | score | parent vendors | Parent-level vendors acquired or IPO'd in exit_window ÷ parent vendors |
| X2_exit_multiple | exit | capital | + | score | disclosed prices | Median price_usd ÷ total funding, for acquirees that raised ≥ $5M; null if fewer than 3 |
| X3_distinct_acquirers | exit | capital | + | score | parent acquisitions | Distinct acquirers of parent-level vendors in exit_window |

## Vendor detail (company agent)
`output/signals/company_vendors.csv` lists one row per (market, young vendor). It feeds "who to call".
- Columns: `market_id, vendor_name, domain, harmonic_urn, founded_year, headcount,
  headcount_added_365d, headcount_growth_365d, stage, last_funding_date`.
- Only young vendors (contracts/definitions.md). At most 20 per market, ordered by `headcount_added_365d` descending.

## Foundation outputs (supervisor)
- `output/foundation/markets.csv`: `market_id, market_name, parent_id, parent_name,
  top_level_name, excluded_reason, n_products_last24, n_reviews_last24, coverage,
  first_review_date`
- `output/foundation/funnel.csv`: `step, markets_remaining`
- `output/run_meta.json`: `attribution_mode`, `snapshot_max_date`, the window bounds, the TUNE values used
