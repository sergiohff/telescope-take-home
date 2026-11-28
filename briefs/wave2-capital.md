# Wave 2: capital-exits agent (0:45-2:15, model sonnet)

MODE: IMPLEMENT. Role: capital-exits pillar. Stop at 2:10 on the clock.
Prepend briefs/_common.md.

Read: contracts/definitions.md, contracts/signal-output.md, output/foundation/markets.csv
(it has parent_id), output/run_meta.json, sql/foundation/ (`vendor_company` include), and
output/discovery/crunchbase.md (column shapes, variant dates).

Your signals (owner = capital):
- E3_early_rounds_per_product
- X1_exit_rate
- X2_exit_multiple
- X3_distinct_acquirers
- L2_same_space_leader_share

Your files:
- sql/signals/capital/*.sql
- output/signals/capital.csv
- output/signals/capital_notes.md

Bridge: market vendors → HARMONIC_URN → MARTS.COMPANY_FUNDING (CB_UUID, TOTAL_FUNDING_USD,
EXIT_TYPE, EXITED_AT) → Crunchbase by uuid.

Order of work:
1. Exits at the PARENT level, over the exit window: X1, X3 and X2.
   - X2 uses only acquirees with ≥ CONST.EXIT_MULTIPLE_MIN_FUNDING_USD raised and needs
     ≥ CONST.EXIT_MULTIPLE_MIN_DISCLOSED disclosed prices, otherwise null.
   - Use EXIT_TYPE/EXITED_AT from COMPANY_FUNDING first, and cross-check against
     Crunchbase acquisitions and IPOs. Report disagreements in your notes.
   - Repeat each parent value on every leaf of that parent.
2. E3: pre-seed to Series B rounds announced in last24 among the market's vendors ÷ active products.
3. L2 (only if time allows after 1-2): the share of young vendors with a current exec
   (founder/C-level title, is_current) who previously held a job at another vendor of the
   same market. Use Crunchbase JOBS joined by uuid. Keep it to the markets in
   markets.csv that pass G1/G2.
4. Write capital.csv and run `uv run python -m pipeline.validate` until it passes.

If short on time, drop L2 first, then X2.

In capital_notes.md:
- exit counts per parent
- the disclosed-price count
- the EXIT_TYPE values seen
- how many acquisitions you think were missed because the acquiree's domain now redirects to the acquirer (estimate from the cross-check)
