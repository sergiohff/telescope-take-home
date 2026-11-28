-- Signals:   L2_same_space_leader_share
-- Question:  Are young vendors led by people who already worked at a competitor in the same market?
-- Method:    Markets passing G1/G2 only. Young vendors (founded >= 2017, headcount 10-1000) of a market's active
--            products; current founder/C-level jobs at the vendor in Crunchbase JOBS; a hit = that person had a
--            past (not current) non-advisor job at a different vendor of the same market. Share of young vendors hit.
-- Assumes:   Vendor -> cb_uuid via COMPANY_FUNDING is right; Crunchbase JOBS covers executives of young startups
--            (26% of jobs lack a start date, so past jobs are taken as is_current = false, not by date).
-- Rejected:  Matching on person name across Harmonic/LinkedIn: no person table is available, uuid is exact.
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
gated_markets AS (
    SELECT mr.market_id
    FROM market_reviews mr
    JOIN leaves l ON l.market_id = mr.market_id AND l.excluded_reason IS NULL
    WHERE mr.window_name IS NOT NULL
    GROUP BY mr.market_id
    HAVING COUNT(DISTINCT mr.product_id) >= 10
       AND SUM(mr.weight) >= 150
),
market_vendors AS (
    SELECT DISTINCT mr.market_id, vc.harmonic_urn
    FROM market_reviews mr
    JOIN gated_markets gm ON gm.market_id = mr.market_id
    JOIN vendor_company vc ON vc.product_id = mr.product_id
    WHERE mr.window_name IS NOT NULL AND vc.harmonic_urn IS NOT NULL
),
vendor_uuid AS (
    SELECT mv.market_id, mv.harmonic_urn, cf.CB_UUID AS cb_uuid, cd.is_young
    FROM market_vendors mv
    JOIN TELESCOPE_PROD.MARTS.COMPANY_FUNDING cf ON cf.HARMONIC_URN = mv.harmonic_urn
    JOIN (SELECT HARMONIC_URN AS urn,
                 (FOUNDED_YEAR >= 2017
                  AND HEADCOUNT BETWEEN 10 AND 1000) AS is_young
          FROM TELESCOPE_PROD.MARTS.COMPANY_DATA
          WHERE HARMONIC_URN IN (SELECT harmonic_urn FROM market_vendors)) cd ON cd.urn = mv.harmonic_urn
    WHERE cf.CB_UUID <> ''
),
current_leaders AS (
    SELECT DISTINCT j."organization_identifier":uuid::string AS org_uuid, j."person_identifier":uuid::string AS person_uuid
    FROM CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.JOBS j
    WHERE j."organization_identifier":uuid::string IN (SELECT cb_uuid FROM vendor_uuid WHERE is_young)
      AND j."is_current"
      AND REGEXP_LIKE(LOWER(j."title"), '.*(founder|chief|\\bc[a-z]o\\b|president).*')
),
past_jobs AS (
    SELECT DISTINCT j."person_identifier":uuid::string AS person_uuid, j."organization_identifier":uuid::string AS org_uuid
    FROM CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.JOBS j
    WHERE j."person_identifier":uuid::string IN (SELECT person_uuid FROM current_leaders)
      AND NOT j."is_current"
      AND NOT REGEXP_LIKE(LOWER(j."title"), '.*(advis|board|investor|mentor).*')
),
vendor_hits AS (
    SELECT DISTINCT yv.market_id, yv.harmonic_urn
    FROM vendor_uuid yv
    JOIN current_leaders cl ON cl.org_uuid = yv.cb_uuid
    JOIN past_jobs pj ON pj.person_uuid = cl.person_uuid AND pj.org_uuid <> yv.cb_uuid
    JOIN vendor_uuid rival ON rival.market_id = yv.market_id AND rival.cb_uuid = pj.org_uuid
    WHERE yv.is_young
),
market_young AS (
    SELECT market_id, COUNT(DISTINCT harmonic_urn) AS n_young FROM vendor_uuid WHERE is_young GROUP BY market_id
),
market_hits AS (
    SELECT market_id, COUNT(*) AS n_hit FROM vendor_hits GROUP BY market_id
)
SELECT gm.market_id, 'L2_same_space_leader_share' AS signal_id,
       IFF(COALESCE(my.n_young, 0) >= 5, COALESCE(mh.n_hit, 0) / my.n_young, NULL) AS value,
       COALESCE(my.n_young, 0) AS n_basis,
       IFF(COALESCE(my.n_young, 0) >= 5, COALESCE(mh.n_hit, 0) || ' of ' || my.n_young || ' young vendors',
           'n_basis ' || COALESCE(my.n_young, 0) || ' < min_n') AS note
FROM gated_markets gm
LEFT JOIN market_young my ON my.market_id = gm.market_id
LEFT JOIN market_hits mh ON mh.market_id = gm.market_id
ORDER BY gm.market_id
