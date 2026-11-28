# Wave 2: company-dynamics agent (0:45-2:15, model sonnet)

MODE: IMPLEMENT. Role: company-dynamics pillar. Stop at 2:10 on the clock.
Prepend briefs/_common.md.

Read: contracts/definitions.md, contracts/signal-output.md, output/foundation/markets.csv,
output/run_meta.json, and sql/foundation/ (reuse the `vendor_company` include: market →
vendor → normalized domain → HARMONIC_URN).

Your signals (owner = company):
- P3_vendor_traffic_growth
- E1_young_vendor_share
- T1_young_headcount_growth
- T2_young_eng_growth
- L1_prior_exit_share
- G3_b2b_vendor_share
- G4_software_vendor_share

Your files:
- sql/signals/company/*.sql
- output/signals/company.csv
- output/signals/company_vendors.csv
- output/signals/company_notes.md

Rules specific to COMPANY_DATA (about 65M rows):
- Touch it only through a join from the market's vendor URN set (via the foundation
  include). Project only the columns you need. Aggregate per market in the same query.
- At most a handful of queries against it in total: design one query per signal group, not one per market.

Order of work:
1. One query per market:
   - matched vendors, young vendors
   - E1, G3_b2b_vendor_share, G4_software_vendor_share
   - medians for P3, T1, T2 over young vendors, with n_basis
   - Null when young vendors < CONST.MIN_N.
   - Confirm whether growth is a fraction or a percent (discovery notes) and keep values as fractions.
2. L1: the share of young vendors with a Prior Exit (or equivalent) highlight. If highlights
   are an ARRAY/VARIANT, use ARRAY_CONTAINS or LATERAL FLATTEN inside the aggregate.
3. company_vendors.csv: young vendors per market, at most 20, ordered by headcount added in 365 days.
   Include stage and last funding date if available.
4. Write company.csv and run `uv run python -m pipeline.validate` until it passes.

If short on time, drop L1 and P3 first.

In company_notes.md:
- coverage per market (matched / active products)
- the young-vendor count distribution
- whether growth values looked like fractions or percents
- any obvious data artifacts (e.g. growth of +5000%)
