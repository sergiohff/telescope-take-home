-- Signals:   none (face-validity review)
-- Question:  For top-20 markets, how do E1 and T1/T2 change if heavily funded young vendors are excluded?
-- Method:    Same vendor set and young definition as sql/signals/company/signals.sql; adds total funding from
--            the funding table via the vendor URN set. Funded = stage series_c/d/e/late, private_equity, post_ipo
--            OR total funding >= 100M USD. "Excl" = young vendors not funded (E1 numerator and medians only).
-- Assumes:   Stage strings are lowercase in COMPANY_DATA.FUNDING_STAGE (company_vendors.csv shows upper case, so compared with LOWER).
-- Rejected:  Dropping funded vendors from the E1 denominator too: kept the denominator (all matched) to show the share lost.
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
market_vendors AS (
    SELECT DISTINCT mr.market_id, vc.vendor_id, vc.harmonic_urn
    FROM market_reviews mr
    JOIN vendor_company vc ON vc.product_id = mr.product_id
    WHERE mr.window_name IS NOT NULL AND vc.harmonic_urn IS NOT NULL
      AND mr.market_id IN (1009692,1009064,1010585,1012436,1080,1652,1012865,257,1005889,90,1082,411,1580,2873,1010786,1011644,1013461,2387,1014089,1797)
),
funding AS (
    SELECT cf.HARMONIC_URN AS harmonic_urn, MAX(cf.TOTAL_RAISED_USD) AS total_funding_usd
    FROM TELESCOPE_PROD.MARTS.COMPANY_FUNDING cf
    JOIN (SELECT DISTINCT harmonic_urn FROM market_vendors) mv ON mv.harmonic_urn = cf.HARMONIC_URN
    GROUP BY cf.HARMONIC_URN
),
vendor_facts AS (
    SELECT cd.HARMONIC_URN AS harmonic_urn,
        MAX(COALESCE(YEAR(cd.FOUNDED_DATE), cd.FOUNDED_YEAR)) AS founded_year,
        MAX(cd.HEADCOUNT) AS headcount,
        MAX(cd.HEADCOUNT_GROWTH_365D) AS headcount_growth,
        MAX(cd.HEADCOUNT_DEPT_GROWTH_365D_ENGINEERING) AS eng_growth,
        MAX(LOWER(cd.FUNDING_STAGE)) AS stage
    FROM TELESCOPE_PROD.MARTS.COMPANY_DATA cd
    JOIN (SELECT DISTINCT harmonic_urn FROM market_vendors) mv ON mv.harmonic_urn = cd.HARMONIC_URN
    GROUP BY cd.HARMONIC_URN
),
flagged AS (
    SELECT mv.market_id, vf.harmonic_urn, vf.headcount_growth, vf.eng_growth, vf.stage, f.total_funding_usd,
        (vf.founded_year >= 2017
         AND vf.headcount BETWEEN 10 AND 1000) AS is_young,
        (vf.stage IN ('series_c','series_d','series_e','series_late','private_equity','post_ipo')
         OR COALESCE(f.total_funding_usd, 0) >= 100000000) AS is_funded
    FROM market_vendors mv
    JOIN vendor_facts vf ON vf.harmonic_urn = mv.harmonic_urn
    LEFT JOIN funding f ON f.harmonic_urn = mv.harmonic_urn
)
SELECT market_id,
    COUNT(*) AS n_matched,
    COUNT_IF(is_young) AS n_young,
    COUNT_IF(is_young AND is_funded) AS n_young_funded,
    COUNT_IF(is_young AND stage IN ('series_c','series_d','series_e','series_late','private_equity','post_ipo')) AS n_young_late_stage,
    COUNT_IF(is_young AND COALESCE(total_funding_usd, 0) >= 100000000) AS n_young_100m,
    COUNT_IF(is_young) / NULLIF(COUNT(*), 0) AS e1_full,
    COUNT_IF(is_young AND NOT is_funded) / NULLIF(COUNT(*), 0) AS e1_excl_funded,
    MEDIAN(IFF(is_young, headcount_growth, NULL)) AS t1_full,
    MEDIAN(IFF(is_young AND NOT is_funded, headcount_growth, NULL)) AS t1_excl,
    COUNT_IF(is_young AND NOT is_funded AND headcount_growth IS NOT NULL) AS n_t1_excl,
    MEDIAN(IFF(is_young, eng_growth, NULL)) AS t2_full,
    MEDIAN(IFF(is_young AND NOT is_funded, eng_growth, NULL)) AS t2_excl,
    COUNT_IF(is_young AND NOT is_funded AND eng_growth IS NOT NULL) AS n_t2_excl
FROM flagged
GROUP BY market_id
ORDER BY market_id
