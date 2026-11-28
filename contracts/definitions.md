# Contract: shared definitions (frozen)

> **Pre-clock design document, kept as history.** The scope gates and signal definitions here are still used; the pillar scoring and weights were replaced by the learned ranking (`review/model_ranking.py`, see README).

Every agent uses these exactly. A change goes through the supervisor, who updates this file
and re-briefs the affected agents. Values marked TUNE are filled in once, after profiling, by
the supervisor only.

## Time
- Snapshot: G2 October 2026. Confirm `MAX(submitted_date)` during discovery; if it differs,
  shift every window so `recent` ends on the last full month.
- `recent` = 2025-10-01 .. 2026-09-30
- `prior` = 2024-10-01 .. 2025-09-30
- `last24` = `prior` + `recent`
- `exit_window` = 2016-10-01 .. 2026-09-30

## Market
- **market** = a G2 leaf category: a category with at least one product and no child categories.
- **market_id** = the G2 category id. **parent_id** = its direct parent. **top_level** = its root.
- Excluded before anything else (with an `excluded_reason`):
  - `other`: the name starts with "Other ".
  - `services`: any ancestor's name contains "Services".
  - `duplicate`: shares ≥ 90% of its products with a larger leaf (only if time allows; the default is off).

## Review attribution
- A review counts toward a market if it falls inside a window and `review_source` is not 'vendor'.
- If `review_for_categories` exists and is populated (≥ 50% non-empty): the review counts with
  weight 1 in each named category (matched by normalized name).
- Otherwise: weight 1/k in each of the product's k leaf categories.
- The mode used is written to `output/run_meta.json` as `attribution_mode`.

## Companies
- **domain normalization:** lowercase; strip the scheme, `www.`, path, query and port; strip a trailing dot.
- **vendor company** = the Harmonic company whose rank-1 domain equals the vendor's normalized
  domain (`VENDOR.COMPANY_WEBSITE`, falling back to `PRODUCT.DOMAIN`).
- **young vendor** = founded in 2017 or later AND headcount between 10 and 1,000.
- **coverage** = the share of a market's active products whose vendor matched a Harmonic company.
- **min_n** = 5. Any signal computed over young vendors, incumbents or exits is null when its
  basis is below min_n, and the note says so.
- **incumbents** = the top 3 vendors by attributed reviews in `last24`.

## Switching
- `previous_solution_used` is normalized: lowercase, punctuation stripped, then matched to `PRODUCT.NAME`.
- **greenfield** bucket: values matching spreadsheet, excel, google sheets, in-house, homegrown,
  manual, paper, none, nothing, email. Counted, never matched to a product.

## Gates (applied by scoring, in this order)
| Gate | Rule | Owner of the input |
|---|---|---|
| G1 | ≥ 10 products with ≥ 1 review in `last24` | foundation |
| G2 | reviews in `last24` ≥ TUNE (rule: keep the top ~60% of non-excluded markets by volume, never below 100) | foundation |
| G3 | `G3_solo_share` ≤ 0.20 AND `G3_b2b_vendor_share` ≥ 0.60 (the second is skipped when coverage < 0.5) | demand, company |
| G4 | `G4_software_vendor_share` ≥ 0.60 (skipped when coverage < 0.5) | company |
| G5 | `P1_review_growth_rel` ≥ 0.9 | demand |

A market failing only the size gates (G1 and/or G2), with P1 ≥ 1.5 and ≥ 5 products, goes
to the **watchlist** instead.

## Scoring
- Every signal becomes a percentile (0-100) among markets that pass all gates. Direction comes
  from `contracts/signal-output.md`.
- A pillar score is the mean of its non-null signal percentiles. A pillar needs at least one non-null signal.
- **Whitespace** = the percentile, re-ranked, of max(Fragmentation, Complacency), where:
  - Fragmentation = the percentile of `W_top3_share` (lower is better).
  - Complacency = the mean percentile of `W_leader_rating_decay`, `W_leader_direction_no`, `W_leader_net_switch_out`.
  - Report which path won.
- Weights (in `pipeline/config.py`, which partners can change):
  whitespace 0.25, pull 0.20, emerging 0.20, exit 0.15, talent 0.10, buyer 0.05, leadership 0.05.
- Annotation signals (kind `annotation`) are shown and never scored.
- **Robustness:** re-rank with equal weights, and with each pillar dropped. A market is
  **robust** if it stays in the top 15 under every variant.
- **Shortlist:** top 5 in depth, the next 10 as one line each, plus the watchlist.
