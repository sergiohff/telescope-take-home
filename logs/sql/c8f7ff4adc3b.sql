-- Signals:   none (model check A: backtest with a proxy label; not scored)
-- Question:  Did markets with early-stage venture activity or exits before Oct 2024 see more early rounds after?
-- Method:    Vendors of products reviewed in W1 (2023-10..2024-09) per leaf, bridged to Crunchbase via cb_uuid.
--            Label = pre_seed/seed/angel/series_a rounds announced 2024-10-01..2026-09-30; feature = same count
--            2022-10-01..2024-09-30. Parent exits = vendors of all leaves of the parent exited before 2024-10-01.
-- Assumes:   Vendor set is fixed at W1 activity (no look-ahead); rounds are credited to every market of a vendor (no 1/k).
-- Rejected:  Vendors active in W2 (starts 2024-10): that would take the feature window past the label start.
WITH
-- begin include foundation/leaves.sql
-- CTE fragment: leaves. Include after WITH. No dependencies.
-- A market is a G2 category with products and no child categories (contracts/definitions.md).
leaves AS (
    SELECT
        c.CATEGORY_ID                                   AS market_id,
        c.NAME                                 AS market_name,
        c.PARENT_ID                            AS parent_id,
        p.NAME                                 AS parent_name,
        root.NAME                              AS top_level_name,
        -- PARENTRY is a dot-separated id path, root first, ending in the category's own id
        -- (e.g. 83.84.21.610), so "under Services" means any ancestor id names Services.
        CASE
            WHEN c.NAME ILIKE 'Other %' THEN 'other'
            WHEN svc.category_id IS NOT NULL THEN 'services'
        END                                                    AS excluded_reason
    FROM ARCHIVE_G2.STANDARD.CATEGORY c
    LEFT JOIN ARCHIVE_G2.STANDARD.CATEGORY p
        ON p.CATEGORY_ID = c.PARENT_ID
    LEFT JOIN ARCHIVE_G2.STANDARD.CATEGORY root
        ON root.CATEGORY_ID = TRY_TO_NUMBER(SPLIT_PART(c.PARENTRY, '.', 1))
    -- Snowflake rejects a correlated EXISTS inside CASE, so ancestry is a derived table.
    LEFT JOIN (
        SELECT DISTINCT c2.CATEGORY_ID AS category_id
        FROM ARCHIVE_G2.STANDARD.CATEGORY c2
        JOIN ARCHIVE_G2.STANDARD.CATEGORY anc
            ON anc.NAME ILIKE '%Services%'
           AND POSITION('.' || anc.CATEGORY_ID || '.' IN '.' || c2.PARENTRY || '.') > 0
    ) svc
        ON svc.category_id = c.CATEGORY_ID
    WHERE NOT EXISTS (
            SELECT 1 FROM ARCHIVE_G2.STANDARD.CATEGORY child
            WHERE child.PARENT_ID = c.CATEGORY_ID
        )
      AND EXISTS (
            SELECT 1 FROM ARCHIVE_G2.STANDARD.CATEGORY_PRODUCT cp
            WHERE cp.CATEGORY_ID = c.CATEGORY_ID
        )
)
-- end include foundation/leaves.sql
,
-- begin include foundation/market_reviews.sql
-- CTE fragments: product_leaves, market_reviews. Requires: leaves.
-- Attribution mode "fractional": a review of a product in k leaves counts 1/k in each, so a
-- multi-category suite cannot inflate every market it sits in. Vendor-solicited reviews are
-- excluded because they track campaigns, not buyer demand.
product_leaves AS (
    SELECT
        cp.PRODUCT_ID                  AS product_id,
        cp.CATEGORY_ID                 AS market_id,
        COUNT(*) OVER (PARTITION BY cp.PRODUCT_ID) AS leaf_count
    FROM ARCHIVE_G2.STANDARD.CATEGORY_PRODUCT cp
    JOIN leaves l
        ON l.market_id = cp.CATEGORY_ID
),
market_reviews AS (
    SELECT
        r.SURVEY_RESPONSE_ID                                     AS review_id,
        pl.product_id                                          AS product_id,
        pl.market_id                                           AS market_id,
        1.0 / pl.leaf_count                                    AS weight,
        r.SUBMITTED_AT::date                   AS review_date,
        CASE
            WHEN r.SUBMITTED_AT::date BETWEEN '2025-10-01'::date AND '2026-09-30'::date THEN 'recent'
            WHEN r.SUBMITTED_AT::date BETWEEN '2024-10-01'::date AND '2025-09-30'::date THEN 'prior'
        END                                                    AS window_name,
        r.STAR_RATING                            AS star_rating,
        r.NPS                                    AS nps,
        r.IS_THIS_PRODUCT_HEADED_IN_THE_RIGHT_DIRECTION                        AS right_direction,
        r.DID_YOU_SWITCH_FROM_ANOTHER_SOFTWARE                               AS switched,
        r.WHICH_SOFTWARE_DID_YOU_SWITCH_FROM                      AS previous_solution,
        r.COMPANY_SEGMENT                                AS buyer_segment,
        r.COMPANY_SIZE                           AS buyer_size,
        LOWER(r.REVIEW_SOURCE)                          AS review_source,
        -- No buyer-domain column exists; the company name is the only buyer key (33% populated).
        LOWER(NULLIF(TRIM(r.COMPANY), ''))  AS buyer_key
    FROM ARCHIVE_G2.STANDARD.REVIEW_V5 r
    JOIN product_leaves pl
        ON pl.product_id = r.PRODUCT_ID
    -- REVIEW_SOURCE has no literal 'vendor' value. Vendor-solicited = 'Invitation from a seller
    -- or affiliate...' and 'G2 Invite. On behalf of seller...'. A bare '%seller%' would also drop
    -- the organic source ('written entirely without invitation ... from G2, a seller, ...').
    -- Removes 190,682 of 429,863 prior and 229,442 of 582,819 recent reviews
    -- (output/discovery/review_source_by_window.csv).
    WHERE NOT (COALESCE(LOWER(r.REVIEW_SOURCE), '') LIKE 'invitation from a seller%'
            OR COALESCE(LOWER(r.REVIEW_SOURCE), '') LIKE '%on behalf of seller%')
)
-- end include foundation/market_reviews.sql
,
-- begin include foundation/vendor_company.sql
-- CTE fragment: vendor_company. No dependencies.
-- One row per G2 product: its vendor and the Harmonic company matched on the normalized
-- domain. G2 has no company id, so the domain is the only bridge (contracts/definitions.md).
-- Several companies can claim the same rank-1 domain; the QUALIFY keeps one per product so
-- a shared domain cannot double-count a vendor.
vendor_company AS (
    SELECT
        p.ID                                    AS product_id,
        p.VENDOR_ID                             AS vendor_id,
        v.NAME                                   AS vendor_name,
        -- G2 stores missing text as '', not NULL, so NULLIF lets a blank vendor website fall
        -- back to the product domain (critic finding).
        REGEXP_REPLACE(
            LOWER(TRIM(COALESCE(NULLIF(TRIM(v.COMPANY_WEBSITE), ''), p.DOMAIN))),
            '^([a-z]+://)?(www\\.)?([^/:?#]+).*$', '\\3'
        )                                                      AS domain,
        ci.HARMONIC_URN                         AS harmonic_urn
    FROM ARCHIVE_G2.STANDARD.PRODUCT p
    LEFT JOIN ARCHIVE_G2.STANDARD.VENDOR v
        ON v.ID = p.VENDOR_ID
    LEFT JOIN TELESCOPE_PROD.MARTS.COMPANY_IDENTIFIERS ci
        ON ci.IDENTIFIER_TYPE = 'domain'
       AND ci.VALUE_RANK = 1
       AND REGEXP_REPLACE(LOWER(TRIM(ci.IDENTIFIER_VALUE)),
                          '^([a-z]+://)?(www\\.)?([^/:?#]+).*$', '\\3')
         = REGEXP_REPLACE(
               LOWER(TRIM(COALESCE(NULLIF(TRIM(v.COMPANY_WEBSITE), ''), p.DOMAIN))),
               '^([a-z]+://)?(www\\.)?([^/:?#]+).*$', '\\3'
           )
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY p.ID
        ORDER BY ci.HARMONIC_URN
    ) = 1
)
-- end include foundation/vendor_company.sql
,
active_w1 AS (
    SELECT DISTINCT market_id, product_id
    FROM market_reviews
    WHERE review_date BETWEEN '2023-10-01'::date AND '2024-09-30'::date
),
market_vendors AS (
    SELECT DISTINCT a.market_id, vc.harmonic_urn
    FROM active_w1 a
    JOIN vendor_company vc ON vc.product_id = a.product_id
    WHERE vc.harmonic_urn IS NOT NULL
),
vendor_cb AS (
    SELECT cf.HARMONIC_URN AS harmonic_urn, cf.CB_UUID AS cb_uuid
    FROM TELESCOPE_PROD.MARTS.COMPANY_FUNDING cf
    WHERE cf.HARMONIC_URN IN (SELECT harmonic_urn FROM market_vendors)
      AND cf.CB_UUID <> ''
),
rounds AS (
    SELECT r."funded_organization_identifier":uuid::string AS org_uuid,
           r."funded_organization_identifier":uuid::string || r."investment_type"
               || r."announced_on"::date::string AS round_key,
           r."announced_on"::date >= '2024-10-01'::date AS is_label
    FROM CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.FUNDING_ROUNDS r
    WHERE r."investment_type" IN ('pre_seed', 'seed', 'angel', 'series_a')
      AND r."announced_on"::date BETWEEN '2022-10-01'::date AND '2026-09-30'::date
),
market_rounds AS (
    SELECT mv.market_id,
           COUNT(DISTINCT IFF(f.is_label, f.round_key, NULL))      AS rounds_label,
           COUNT(DISTINCT IFF(NOT f.is_label, f.round_key, NULL))  AS rounds_feature
    FROM market_vendors mv
    JOIN vendor_cb m ON m.harmonic_urn = mv.harmonic_urn
    JOIN rounds f ON f.org_uuid = m.cb_uuid
    GROUP BY mv.market_id
),
market_parent AS (
    SELECT market_id, COALESCE(NULLIF(parent_id, 0), market_id) AS parent_key
    FROM leaves
    WHERE excluded_reason IS NULL
),
parent_products AS (
    SELECT cp.PRODUCT_ID AS product_id, mp.parent_key
    FROM ARCHIVE_G2.STANDARD.CATEGORY_PRODUCT cp
    JOIN market_parent mp ON mp.market_id = cp.CATEGORY_ID
),
parent_vendors AS (
    SELECT DISTINCT pl.parent_key, vc.harmonic_urn
    FROM parent_products pl
    JOIN vendor_company vc ON vc.product_id = pl.product_id
    WHERE vc.harmonic_urn IS NOT NULL
),
vendor_exit AS (
    SELECT pv.parent_key, pv.harmonic_urn,
           MAX(cf.CB_UUID) AS cb_uuid,
           BOOLOR_AGG(cf.EXIT_TYPE IN ('acquired', 'ipo')
                      AND cf.EXITED_AT < '2024-10-01'::date) AS mart_exit
    FROM parent_vendors pv
    LEFT JOIN TELESCOPE_PROD.MARTS.COMPANY_FUNDING cf ON cf.HARMONIC_URN = pv.harmonic_urn
    GROUP BY pv.parent_key, pv.harmonic_urn
),
parent_exits AS (
    SELECT ve.parent_key, COUNT(*) AS parent_vendors,
           COUNT_IF(COALESCE(ve.mart_exit, FALSE) OR a."acquiree_identifier":uuid::string IS NOT NULL) AS parent_exits
    FROM vendor_exit ve
    LEFT JOIN (SELECT DISTINCT "acquiree_identifier":uuid::string FROM CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.ACQUISITIONS
               WHERE "announced_on":value::date < '2024-10-01'::date) a
        ON a."acquiree_identifier":uuid::string = ve.cb_uuid
    GROUP BY ve.parent_key
)
SELECT l.market_id, mp.parent_key,
       (SELECT COUNT(*) FROM active_w1 a WHERE a.market_id = l.market_id) AS products_w1,
       (SELECT COUNT(*) FROM market_vendors v WHERE v.market_id = l.market_id) AS vendors_w1,
       COALESCE(r.rounds_label, 0) AS rounds_label,
       COALESCE(r.rounds_feature, 0) AS rounds_feature,
       COALESCE(pe.parent_exits, 0) AS parent_exits,
       COALESCE(pe.parent_vendors, 0) AS parent_vendors
FROM leaves l
JOIN market_parent mp ON mp.market_id = l.market_id
LEFT JOIN market_rounds r ON r.market_id = l.market_id
LEFT JOIN parent_exits pe ON pe.parent_key = mp.parent_key
ORDER BY l.market_id
