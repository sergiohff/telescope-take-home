# Wave 2: demand-competition agent (0:45-2:15, model sonnet)

MODE: IMPLEMENT. Role: demand-competition pillar. Stop at 2:10 on the clock.
Prepend briefs/_common.md.

Read: contracts/definitions.md, contracts/signal-output.md, output/foundation/markets.csv,
output/run_meta.json, and the foundation SQL in sql/foundation/ (reuse it via `-- @include`).

Your signals (registry ids; owner = demand):
- P1_review_growth_rel
- P2_buyer_breadth_growth_rel
- W_top3_share
- W_hhi
- W_leader_rating_decay
- W_leader_direction_no
- W_leader_net_switch_out
- A_greenfield_switch_share
- A_switch_to_young_share
- E2_new_product_share
- B1_mid_ent_share
- G3_solo_share

Your files:
- sql/signals/demand/*.sql
- output/signals/demand.csv
- output/signals/demand_notes.md

Order of work. Each step must produce rows before the next starts:
1. P1, P2, B1, G3_solo_share, E2: one query on attributed reviews per market and window.
   Exclude review_source = 'vendor'. Compute the G2-wide ratios in the same query (or a sibling query).
2. W_top3_share, W_hhi: vendor shares of attributed last24 reviews. Incumbents = the top 3 vendors.
3. W_leader_rating_decay, W_leader_direction_no: over incumbents' reviews per window.
   Null when the incumbent review count is below CONST.MIN_N in either window.
4. Switching: W_leader_net_switch_out, A_greenfield_switch_share, A_switch_to_young_share.
   - Normalize previous_solution names as in definitions.md.
   - Report the match rate to PRODUCT names in your notes.
   - A_switch_to_young_share needs the young-vendor flag. Use the foundation `vendor_company`
     include, or leave it null with a note if not ready.
5. Write demand.csv in the long format, then run `uv run python -m pipeline.validate` until
   your file passes.

If you're short on time, drop step 4 first (switching), then step 3. Steps 1-2 are mandatory.

In demand_notes.md: the review counts per window (market and G2-wide), the attribution mode
used, the switching match rate, and the 5 markets with the most extreme values per signal
(a sanity check).
