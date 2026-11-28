# Fake warehouse: planted patterns and known traps

Synthetic data, seed 42, `SEED_VERSION = "1"` in `seed.py`. Nothing here comes from Telescope.
Numbers below were measured on the seeded file with `review_source <> 'vendor'`, named-category
attribution (`REVIEW_FOR_CATEGORIES`) and the windows in `contracts/definitions.md`.
They move if generation code changes; re-measure after a reseed.

## Shape

| Table | Rows | Notes |
|---|---|---|
| ARCHIVE_G2.STANDARD.CATEGORY | 108 | 13 top levels, 18 mid parents, 77 leaves. `PARENTRY` = `"Sales Software > CRM Software"` (includes itself), `PARENTRY_DEPTH` = 1 for top level |
| ARCHIVE_G2.STANDARD.PRODUCT / VENDOR | 888 / 522 | `COMPANY_WEBSITE` mixes `https://www.x.io/`, `https://x.io`, `http://www.x.io/about`, `x.io`, upper case, `https://app.x.io/` (never matches) and NULL (fall back to `PRODUCT.DOMAIN`) |
| ARCHIVE_G2.STANDARD.REVIEW_V5 | 82,651 | 2022-01-01 .. 2026-10-14; G2-wide recent/prior = 1.19; ~5% `vendor` source; `REVIEW_FOR_CATEGORIES` ARRAY non-empty on ~70% (25% NULL, 5% `[]`, 3% lower-cased names) |
| TELESCOPE_PROD.MARTS.* | 2.4k companies | ~72% of vendors match on a rank-1 domain after normalization |
| CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.* | 1.7k orgs | lowercase columns; `ACQUISITIONS."announced_on"`, `JOBS."started_on"/"ended_on"` are VARIANT `{"precision","value"}` (12% month precision) |
| ARCHIVE_REVELIO.TELESCOPE.*_202609 | 1.4k RCIDs | `MONTH` = `'YYYY-MM'` 2024-01..2026-09, `CHURN_RATE` = outflow / count, `HEADCOUNT_GROWTH_RATE` monthly |

Value formats: `USER_COMPANY_SEGMENT` in `Small-Business` / `Mid-Market` / `Enterprise`;
`USER_COMPANY_SIZE` in `Myself Only`, `2-10 employees` .. `10,001+ employees`;
`GOING_IN_RIGHT_DIRECTION` and `SWITCHED_FROM_ANOTHER_SOLUTION` in `Yes` / `No` / `Don't Know` / NULL;
`REVIEW_SOURCE` in `organic` / `g2_incentivized` / `vendor`; `STAR_RATING` in half stars;
`CUSTOMER_TYPE` in `B2B` / `B2C` / `B2G`; `TECHNOLOGY_TYPE` in `Software`, `Artificial Intelligence`,
`Data Analytics`, `Hardware`, `Blockchain`, `Robotics`, `Sensors` or NULL; `STAGE` in Harmonic
values (`PRE_SEED` .. `SERIES_E`, `STEALTH`, `VENTURE_UNKNOWN`, `EXITED`);
`COMPANY_FUNDING.EXIT_TYPE` in `ACQUISITION` / `IPO`; `EMPLOYEE_HIGHLIGHTS` includes `Prior Exit`;
Crunchbase `"investment_type"` lowercase (`pre_seed`, `seed`, `series_a` ..).

## Planted markets (what a correct ranking shows)

P1 = market recent/prior ÷ G2 recent/prior. top3 = top-3 vendor share of last24.

| # | Leaf (parent) | Planted | Measured | Expected outcome |
|---|---|---|---|---|
| 1 | **AI Sales Assistant Software** (Sales Software > Sales Intelligence) | hot and fragmented: 26 products, one young vendor each, 45% launched in last24, 2.1x yearly growth, latest rounds in last24 | P1 1.78 (highest among gate-passing leaves), top3 0.26, last24 525, young share 0.82, young median headcount growth +79%, 26 pre-seed..B rounds in last24, Prior Exit on ~45% of young vendors | passes all gates, ranks top 5 via fragmentation + pull + emerging + talent |
| 2 | **Field Service Management Software** (Supply Chain & Logistics Software > Field Operations) | complacent incumbent: leader product `Prismvault AI` holds ~55% of reviews | top3 0.83, leader stars 4.53 → 4.15, leader recent "No" 0.42 (incumbents 0.36), 92 last24 switch-ins name the leader, P1 1.26; young challengers' leadership previously worked at the leader (L2) | passes gates, ranks high via the complacency path of whitespace (fragmentation path loses) |
| 3 | **CRM Software** (Sales Software) | mature and concentrated | top3 0.75, incumbent stars flat (decay −0.06), "No" 0.02, young vendor share 0.00, P1 1.07 | passes gates, ranks low |
| 4 | **Personal Finance Software** (Finance & Accounting Software > Budgeting) | consumer-ish | recent "Myself Only" share 0.47; B2B vendor share 0.54 | fails G3 |
| 5 | **Online Fax Software** (Collaboration & Productivity Software > Communication) | fading, 0.68x yearly | P1 0.56 | fails G5 |
| 6 | **AI Agent Builders Software** (Artificial Intelligence Software > Generative AI) | too new: 6 products, all young vendors, 3x yearly | last24 64 reviews, P1 1.98 | fails G2 (below any TUNE ≥ 100) → watchlist. **Contract gap:** 6 products also fails G1 (≥ 10), and the watchlist rule says "failing only G2". It reaches the watchlist only if the watchlist check waives G1 in favour of `WATCHLIST_MIN_PRODUCTS = 5`. Supervisor decision. |
| 7 | **Identity Management** parent: IAM, PAM and SSO leaves (Security Software) | exit-heavy parent | 19 of 45 parent vendors exited (ACQUISITION, 2016-10..2026-09), 15 disclosed `price_usd` on acquirees with ≥ $5M funding at 2.5-9x funding, 17 distinct acquirers. Next best parent: 3 exits, ≤ 1 disclosed | X1/X2/X3 high on all three leaves; leaves pass gates (P1 1.15 / 1.14 / 1.23) |
| 8 | **Construction Estimating Software** (Construction Software) | greenfield switching | 71% of switch reviews come from `Excel`, `spreadsheets`, `Google Sheets`, `Manual process`, `pen and paper`, `None`...; next leaf ≤ 0.2 | `A_greenfield_switch_share` clearly highest (annotation only); passes gates (P1 1.23) |
| 9 | **Webinar Software** (Marketing Software > Events) | vendor review campaign: product `Clearfield Webinar` gets ~1,500 `vendor` reviews, 2026-02..2026-05, 5 stars | recent/prior 8.9 with vendor reviews; P1 1.34 without | neutral once `review_source = 'vendor'` is excluded; a pipeline that keeps them shows a fake hot market |
| + | **POS Systems** (Data & Analytics Software > Retail Systems) | hardware vendors | software-type vendor share 0.00 among matched (70% `Hardware`), P1 1.20 | fails G4 only |

Exclusions: `Other Sales Software`, `Other Marketing Software`, `Other Security Software` (catch-alls)
and the `Professional Services` branch (`Digital Marketing Agencies`, `SEO Services`,
`Cloud Migration Services`, `Managed Security Services Providers`). Trap: the top level
`Customer Service Software` and the leaf `Customer Self-Service Software` contain "Service",
not "Services", and must NOT be excluded.

Baseline leaves draw sizes and growth at random (yearly growth ~N(1.10, 0.09)); a few land
high on P1 by chance (Data Labeling Software 1.23, SSO 1.23), which is realistic noise.

## Join traps

- Two stale Harmonic records claim the same rank-1 domain as live vendors (`novaframe.com`,
  `atlasscale.com`): a domain join without a tie-break duplicates those vendors.
- ~20% of companies carry a rank-2 alias domain (`get<domain>`, `<name>.net`): filter `VALUE_RANK = 1`.
- `PRODUCT.DOMAIN` can carry a path (`www.x.io/cloud`); normalization must strip it.
- Multi-homed products (26% of baseline products in 2-4 leaves) only in baseline leaves;
  planted leaves are single-homed so their signals stay clean.
- `REVIEW_FOR_CATEGORIES` names match `CATEGORY.NAME` exactly except 3% lower-cased: match on
  normalized names.
- ~7% of baseline products are dormant (last review before mid-2024).

## SQL the fake does not translate (sqlglot 30.x → DuckDB)

Works: three-part names, `"col":path::type` on VARIANT (rewritten to `->>`), `GET_PATH`,
`LATERAL FLATTEN(input => array)` / `TABLE(FLATTEN(...))` exposing `value`, `ARRAY_SIZE`,
`ARRAY_CONTAINS`, `IFF`, `DIV0`, `QUALIFY`, `ILIKE ANY`, `REGEXP_LIKE`, `MEDIAN`,
`PERCENTILE_CONT ... WITHIN GROUP`, `LISTAGG`, `TO_CHAR(date, 'YYYY-MM')` (patched),
`SHOW TABLES|SCHEMAS|DATABASES|COLUMNS`, `DESCRIBE TABLE`, `<DB>.INFORMATION_SCHEMA.COLUMNS|TABLES`.

Does not work or differs (avoid in pipeline SQL, or expect the real warehouse to differ):
- `PARSE_URL` (missing in DuckDB): normalize domains with `REGEXP_REPLACE` / `SPLIT_PART`.
- `FLATTEN` exposes only `value`: `index`, `key`, `path`, `seq` fail; `outer => TRUE` is ignored.
- `FLATTEN` over a VARIANT JSON value (e.g. `PARSE_JSON(...)`) fails; arrays only.
- `RATIO_TO_REPORT` missing: use `x / SUM(x) OVER ()`.
- `DATEADD` on a DATE returns a timestamp (`2025-01-02T00:00:00`), Snowflake returns a date.
- `DATE_TRUNC` on a DATE may come back as a timestamp string.
- Unquoted lowercase Crunchbase columns (`acquiree_uuid`) work here but fail in Snowflake:
  always double-quote them.
- Raw VARIANT/ARRAY values are returned as JSON text (`FAKE_MCP_VARIANT=native` returns lists).
