# Schema reference (pre-clock, public sources only)

Built 2026-11-26 from public vendor documentation. Nothing here came from Telescope's
warehouse or proxy. Telescope's copies may rename or reshape columns: every name below
is a hypothesis to confirm in the first 15 minutes on the clock (INFORMATION_SCHEMA + LIMIT 5).

Legend: [doc] = from vendor docs, [prompt] = from the take-home prompt, [guess] = inference.

---

## 1. MARTS.COMPANY_DATA (Harmonic-sourced, ~65M rows, NEVER scan)

Sources: support.harmonic.ai articles 6480774 (data fields), 10657032 (list fields),
7352500 (tags), 6882209 (funding stage), 7884631 (company type). Accessed 2026-11-26.

**Identifiers** [doc]: `entity_urn` (= HARMONIC_URN [guess]), `website.domain`, `website_domain_aliases`,
`socials.linkedin.url`, `socials.crunchbase.url`.

**Firmographics** [doc]: `name`, `founding_date.date` + `founding_date.granularity`, `stage`,
`company_type` (STARTUP / UNKNOWN), `ownership_status`, `customer_type`, `location.*`, `headcount`,
`corrected_headcount`, `tags_v2[]` (type, display_value, is_primary_tag),
`leadership_prior_companies[]`, `employee_highlights[]` (e.g. Prior Exit, Top Company Alum),
`related_companies.acquired_by`.

**Tags v2 types** [doc]:
- `MARKET_VERTICAL` (19 GICS-like sectors) and `MARKET_SUB_VERTICAL`
- `TECHNOLOGY_TYPE`: Artificial Intelligence, AR/VR, Biotechnology, Blockchain, Data Analytics, Hardware, Manufacturing, Robotics, Sensors, Software
- `CUSTOMER_TYPE`: Business (B2B), Consumer (B2C), Government (B2G)
- `PRODUCT_TYPE`: Goods / Service
- **Harmonic's own "B2B SaaS" preset** = customer type B2B AND technology in (Software, Data Analytics, AI) AND vertical in (Business Services, Financial Services, Communications & IT). Reusable as our qualification filter, with a citation.

**Growth windows** [doc]: headcount, departmental headcount (`headcount_<dept>`: advisor,
customer_success, data, design, engineering, finance, legal, marketing, operations, people,
product, sales, support, other), LinkedIn followers: 14d/30d/90d/180d/365d, each as value,
real change, percent change. Web traffic: 30d/90d/180d/365d.
- The prompt also mentions a **2y window**, which is not in Harmonic's docs, so it's probably a Telescope addition [prompt].

**Funding** [doc]: `funding.funding_total`, `num_funding_rounds`, `last_funding_at`,
`last_funding_type` (~150 values incl. M_AND_A, IPO, SPAC), `funding_stage`, `valuation_info`.
- `stage` values: VENTURE_UNKNOWN, STEALTH, PRE_SEED, SEED, SERIES_A..SERIES_K_PLUS, EXITED.
- EXITED means the last round was M&A, buyout, merger or IPO.

**Telescope MARTS helpers** [prompt only, no public doc]:
- `MARTS.COMPANY_FUNDING`: HARMONIC_URN to CB_UUID, reconciled funding totals, EXIT_TYPE, EXITED_AT.
- `MARTS.COMPANY_IDENTIFIERS`: filter on IDENTIFIER_TYPE ('domain' / 'linkedin') and VALUE_RANK = 1, returns HARMONIC_URN.

---

## 2. ARCHIVE_G2.STANDARD (October 2026 snapshot)

Sources: documentation.g2.com reviews / buyer-intent / market-intelligence data dictionaries,
research.g2.com/methodology/categorization. Accessed 2026-11-26.

**Important:** the public dictionaries describe G2's *seller feed* (one vendor's own reviews).
Telescope's archive is the broader dataset, which the prompt describes as having
PRODUCT, VENDOR, CATEGORY_PRODUCT, CATEGORY (PARENTRY, PARENTRY_DEPTH) and REVIEW_V5.
Expect REVIEW_V5 to resemble the reviews dictionary below. The other tables have no public doc.

### REVIEW_V5 (~3.9M rows) [doc, seller-feed names]

| Group | Columns |
|---|---|
| Identifiers | `review_id`, `product_id`, `reviewed_product`, `review_for_categories` (array of category NAMES, no IDs) |
| Date | `submitted_date` (date) |
| Scores | `star_rating` 0-5, `nps` 0-10, 1-7 sub-scores: `meets_requirements`, `price`, `ease_of_setup`, `ease_of_admin`, `ease_of_use`, `quality_of_support`, `ease_of_doing_business_with`; `going_in_right_direction` (Yes/No/Don't Know) |
| Switching | `switched_from_another_solution` (Yes/No/Don't Know), `previous_solution_used` (product NAME, no ID), `reason_for_switching` (free text) |
| Buyer | `user_company_segment` (Small Business / Mid Market / Enterprise), `user_company_size` (bands from "Myself Only" to 10,001+), `user_company_industry`, `user_country`, `user_company_domain` |
| Trust | `review_source` (g2_incentivized, organic, vendor...), `review_incentivized`, `user_role` |
| Commercial | `annual_cost`, `contract_term`, `users_purchased`, `deployment_type`, `experience_with_product` |

Notes:
- **No switched-to field:** the reviewed product IS the destination. Switching flows are previous_solution_used → product_id.
- `previous_solution_used` is a name. Mapping it to a product needs a name join to PRODUCT [guess].
- `user_company_size = 'Myself Only'` plus Small Business is a hobbyist/consumer signal for the B2B-buyer test.
- `review_source = 'vendor'` may be vendor-solicited, so consider down-weighting it.

### BUYERINTENT (~192M rows, NEVER scan) [doc]
- Columns: `visit_date`, `product_id`, `category_id` (only when visit_type = category), `visit_type`, `buying_stage`, `company_domain`, `company_employees`, `total_page_views`.
- Probably skip it in v1; only use it with a tight date + category filter.

### Category taxonomy (methodology) [doc]
- It's a tree: **parent categories hold no products; products sit only in leaf categories.**
- A product goes into EVERY leaf whose feature requirements it meets, so products are multi-homed. Market-share math must not assume one category per product.
- G2 wants ≥10 products before creating a category, which gives a natural minimum size.
- "Other ..." categories are catch-alls, so exclude them from ranking.
- Roll-up categories duplicate existing ones, so exclude them or deduplicate.
- Vertical vs horizontal categories exist (e.g. church presentation software).

---

## 3. CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC

Sources: data.crunchbase.com/docs/legacy-csv-field-mapping.md, data-dictionary.md (partial;
the Snowflake support article returned 403). Accessed 2026-11-26. Per the prompt: lowercase
names, must be double-quoted; dates come as `{precision, value}` variants.

| Table | Key columns |
|---|---|
| `"organizations"` | `"uuid"`, `"name"`, `"domain"`, `"category_list"`, `"category_groups_list"`, `"founded_on"`, `"status"`, `"num_exits"`, `"total_funding_usd"`, `"employee_count"` |
| `"acquisitions"` | `"acquiree_uuid"`, `"acquirer_uuid"`, `"acquisition_type"`, `"announced_on"` (precision variant), `"price"`, `"price_currency_code"`, `"price_usd"` |
| `"ipos"` | `"org_uuid"`, `"went_public_on"`, `"money_raised_usd"`, `"valuation_price_usd"`, `"stock_exchange_symbol"` |
| `"funding_rounds"` | `"org_uuid"`, `"announced_on"`, `"investment_type"`, `"raised_amount_usd"`, `"post_money_valuation_usd"` |
| `"investments"` | `"funding_round_uuid"`, `"investor_uuid"`, `"is_lead_investor"` |
| `"people"` | `"uuid"`, `"featured_job_title"`, `"featured_job_organization_uuid"` |
| `"jobs"` | `"person_uuid"`, `"org_uuid"`, `"title"`, `"is_current"`, `"started_on"`, `"ended_on"` (precision variants), `"job_type"` |

Notes:
- Snowflake names may be the nested v4 form (`"price":"value_usd"`, `"announced_on":"value"`) rather than the flat CSV names. Check on the clock.
- **Exit multiple** = `price_usd` / total funding raised (from COMPANY_FUNDING). Price is often undisclosed, so also count exits.
- **Leadership signal:** "jobs" for current execs (C-level / founder titles) with prior `"jobs"` rows at orgs in the same category. A Harmonic shortcut: `leadership_prior_companies`, `employee_highlights` (Prior Exit).

---

## 4. ARCHIVE_REVELIO.TELESCOPE.*_202609 (optional, ALWAYS filter by RCID)

Source: data-dictionary.reveliolabs.com (data.html, methodology.html). Accessed 2026-11-26.

- **COMPANY_REF** [doc]: `rcid`, `company`, `year_founded`, `url`, `linkedin_url`, `naics_code`, `ultimate_parent_rcid`. The `SAAS_COMPANY` flag is a Telescope/custom addition [prompt], not in the public docs.
- **GROWTH_METRICS** [prompt]: `CHURN_*` columns. The public docs only give raw monthly `count`, `inflow`, `outflow`, `external_inflow/outflow` per rcid × month. Churn ≈ outflow / count, but **verify the definition on the clock**.
- **INDIVIDUAL_POSITION** (billions of rows) [doc]: `user_id`, `rcid`, `startdate`, `enddate` (null = current or unknown), `title_raw`, `role_k*`, `seniority` 1-7. A possible leadership-tenure source, but heavy; only for a shortlist of RCIDs.
- Caveats: counts are modeled (weighted, fractional), recent months are nowcast and get revised, and subsidiaries roll into the parent.

### Revelio public samples (downloaded 2026-11-26)
Folder: /Users/sergiolemoshermsdorff/Documents/telescope-take-home/prep/samples/revelio
Source: revelio-client-sample.s3.us-east-2.amazonaws.com (linked from the Revelio data dictionary). About 5 MB total.

What they confirm:
- Column names are **lowercase** in most samples and UPPERCASE in a few (cosmos, review trends). In Snowflake, expect uppercase unquoted names.
- **Workforce dynamics** columns: `rcid, company, seniority, region, country, state, metro_area, job_category, month ('YYYY-MM'), count (fractional), inflow, outflow, salary`. There's no churn column, so churn has to be derived. Telescope's `GROWTH_METRICS.CHURN_*` is their own derivation.
- **Positions** columns: `startdate` as 'YYYY-MM-DD', a **blank `enddate` = current role**, `seniority` 1-7, `rcid`, `company_linkedin_url` without the scheme (`linkedin.com/company/...`).
- **Null markers:** the literal string `"empty"` appears as a null marker in location fields, alongside real blanks. Handle both.
- **company_ref sample** is synthetic ("Company P", "www.website.com"). Useful for shape only, not for domain matching.
- **LinkedIn URL formats differ** between files (`http://linkedin.com/company/x` vs `linkedin.com/company/x`), so normalize before any join.
- **People's names are masked** (`******`). Company names in positions are real; no personal data is exposed.

Use: realistic rows for the mock MCP server, and a parser test for blank/"empty" handling.

---

## Open questions for the 15-minute discovery step
1. REVIEW_V5 column names vs the seller-feed dictionary; is `review_for_categories` present, or only CATEGORY_PRODUCT?
2. CATEGORY: what PARENTRY / PARENTRY_DEPTH look like (path string? array? parent id?).
3. Are COMPANY_DATA tags/verticals/customer_type flat columns or VARIANT?
4. Crunchbase: flat CSV names or nested v4 objects?
5. Revelio CHURN_* definition and window.
