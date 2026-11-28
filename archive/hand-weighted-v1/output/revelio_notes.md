# Revelio notes (T3_young_churn, annotation only, never scored)

SQL: `sql/signals/revelio/young_churn.sql`. The vendor list arrives as `--param vendor_pairs`, built by
`pipeline/run_all.py` (`revelio_params`) from the current top 30 in `output/scored_markets.csv` and their young
vendors in `output/signals/company_vendors.csv`; Revelio runs after scoring. (Supervisor change: the first version
embedded 432 literal pairs from a scratchpad generator, which was not reproducible.)
Output: `output/signals/revelio.csv` (30 rows, one per top-30 market).

## Churn column as confirmed
- `GROWTH_METRICS_202609` is a snapshot, not a monthly series. Value used: `CHURN_1Y` (config `RV_GROWTH.CHURN`), the 1-year window column.
- Whole-company row confirmed: `CATEGORY_TYPE = 'full company'`, `CATEGORY = 'NA'` (checked on RCIDs 987860 and 93412476 plus 5 others; other types are country, job category, seniority, seniority_group).
- Numerator/denominator: Revelio's definition is not documented in the warehouse; read as share of employees who left in the 12 months to the 202609 snapshot (values 0.11-0.25 are fractions). This is an assumption, not confirmed from vendor docs.
- Per market: median of CHURN_1Y over mapped young vendors; null when fewer than CONST.MIN_N (5) vendors have a value. `n_basis` = vendors with a CHURN_1Y value.

## Decisions
- Mapped on `COMPANY_REF.URL` = vendor domain (Revelio URL is a bare host, e.g. contracthero.com): 403 of 432 vendor rows mapped (93.3%); 29 unmapped. If a domain had several RCIDs, take IS_DOMAIN_PRIMARY, then largest COUNT.
- No LINKEDIN_URL fallback: company_vendors.csv carries no LinkedIn URL (0 of 432), and name matching is not allowed by the guard.
- Vendors mapped but with null CHURN_1Y are dropped: 370 of 403 mapped (91.8%) have a value.

## Results
- 26 of 30 markets have a value (range 0.112 to 0.248); 4 are null for n_basis < 5: markets 1011149, 1014122, 1652, 563.

## Caveats
- company_vendors.csv holds at most 20 young vendors per market (the company agent's ranked list), so churn is over those, not all young vendors.
- Revelio counts are modeled/nowcast (profile-based), and small companies (10 to ~50 employees) have noisy 1-year churn; the median limits but does not remove this.
- The snapshot is 202609, so the "latest 12 months" ends at the snapshot month, not at today's date.
