-- Signals:   P3_vendor_traffic_growth, E1_young_vendor_share, T1_young_headcount_growth,
--            T2_young_eng_growth, L1_prior_exit_share, G3_b2b_vendor_share, G4_software_vendor_share
-- Question:  How young, fast-growing, B2B and software-heavy is the vendor set of each market?
-- Method:    Vendors = products with a review in last24 (same set as foundation coverage), matched to
--            Harmonic by domain, one row per distinct vendor URN. Young = founded >= 2017 (YEAR of
--            FOUNDED_DATE, else FOUNDED_YEAR) and headcount 10-1000. Medians are over young vendors
--            with a non-null growth value; growth stays a fraction. Null when basis < MIN_N.
-- Assumes:   Growth columns are fractions (0.125 = +12.5%); a vendor in k leaves counts fully in each.
-- Rejected:  Averaging growth: web-traffic growth has outliers up to +1070% (10.7), so the median is used.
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
    WHERE mr.window_name IS NOT NULL
      AND vc.harmonic_urn IS NOT NULL
),
vendor_facts AS (
    SELECT
        cd.HARMONIC_URN                                   AS harmonic_urn,
        MAX(COALESCE(YEAR(cd.FOUNDED_DATE), cd.FOUNDED_YEAR)) AS founded_year,
        MAX(cd.HEADCOUNT)                        AS headcount,
        MAX(cd.HEADCOUNT_GROWTH_365D)            AS headcount_growth,
        MAX(cd.HEADCOUNT_DEPT_GROWTH_365D_ENGINEERING)                  AS eng_growth,
        MAX(cd.WEB_TRAFFIC_GROWTH_365D)              AS traffic_growth,
        MAX(CASE WHEN cd.CUSTOMER_TYPE = 'B2B' THEN 1 ELSE 0 END) AS is_b2b,
        MAX(CASE WHEN cd.IS_SOFTWARE THEN 1 ELSE 0 END)           AS is_software,
        MAX(LOWER(cd.FUNDING_STAGE))                     AS stage
    FROM TELESCOPE_PROD.MARTS.COMPANY_DATA cd
    JOIN (SELECT DISTINCT harmonic_urn FROM market_vendors) mv
        ON mv.harmonic_urn = cd.HARMONIC_URN
    GROUP BY cd.HARMONIC_URN
),
vendor_raised AS (
    SELECT cf.HARMONIC_URN AS harmonic_urn, MAX(cf.TOTAL_RAISED_USD) AS raised_usd
    FROM TELESCOPE_PROD.MARTS.COMPANY_FUNDING cf
    WHERE cf.HARMONIC_URN IN (SELECT harmonic_urn FROM market_vendors)
    GROUP BY 1
),
young_flagged AS (
    SELECT mv.market_id, vf.*,
        (vf.founded_year >= 2017
         AND vf.headcount BETWEEN 10 AND 1000) AS is_young,
        -- Funded-scale-up cap (config.YOUNG_FUNDED_CAP_ON), E1 only: Legora (Series E, $1.4B) is
        -- young but not an early-stage entrant. T1/T2/P3 keep every young vendor, because scale-up
        -- hiring is the "category supports scaling businesses" evidence, and capping them thinned
        -- bases below MIN_N (a null then raised totals through renormalisation).
        (1 = 1
         AND (COALESCE(vf.stage, '') IN ('series_c', 'series_d', 'series_e', 'series_late',
                                         'private_equity', 'post_ipo')
              OR COALESCE(vr.raised_usd, 0) >= 100000000))         AS is_funded_scaleup
    FROM market_vendors mv
    JOIN vendor_facts vf ON vf.harmonic_urn = mv.harmonic_urn
    LEFT JOIN vendor_raised vr ON vr.harmonic_urn = mv.harmonic_urn
),
market_stats AS (
    SELECT
        market_id,
        COUNT(*)                                                  AS n_matched,
        SUM(is_b2b)                                               AS n_b2b,
        SUM(is_software)                                          AS n_software,
        COUNT_IF(founded_year IS NULL)                            AS n_no_founded,
        COUNT_IF(is_young)                                        AS n_young,
        COUNT_IF(is_young AND NOT is_funded_scaleup)              AS n_early_stage,
        MEDIAN(IFF(is_young, headcount_growth, NULL))             AS med_headcount_growth,
        COUNT_IF(is_young AND headcount_growth IS NOT NULL)       AS n_headcount,
        MEDIAN(IFF(is_young, eng_growth, NULL))                   AS med_eng_growth,
        COUNT_IF(is_young AND eng_growth IS NOT NULL)             AS n_eng,
        MEDIAN(IFF(is_young, traffic_growth, NULL))               AS med_traffic_growth,
        COUNT_IF(is_young AND traffic_growth IS NOT NULL)         AS n_traffic
    FROM young_flagged
    GROUP BY market_id
),
long_rows AS (
    SELECT l.market_id, s.signal_id,
        CASE s.signal_id
            WHEN 'E1_young_vendor_share'       THEN ms.n_early_stage / NULLIF(ms.n_matched, 0)
            WHEN 'G3_b2b_vendor_share'         THEN ms.n_b2b / NULLIF(ms.n_matched, 0)
            WHEN 'G4_software_vendor_share'    THEN ms.n_software / NULLIF(ms.n_matched, 0)
            WHEN 'P3_vendor_traffic_growth'    THEN IFF(ms.n_traffic >= 5, ms.med_traffic_growth, NULL)
            WHEN 'T1_young_headcount_growth'   THEN IFF(ms.n_headcount >= 5, ms.med_headcount_growth, NULL)
            WHEN 'T2_young_eng_growth'         THEN IFF(ms.n_eng >= 5, ms.med_eng_growth, NULL)
        END AS value,
        CASE s.signal_id
            WHEN 'P3_vendor_traffic_growth'    THEN ms.n_traffic
            WHEN 'T1_young_headcount_growth'   THEN ms.n_headcount
            WHEN 'T2_young_eng_growth'         THEN ms.n_eng
            WHEN 'L1_prior_exit_share'         THEN ms.n_young
            ELSE ms.n_matched
        END AS n_basis,
        CASE
            WHEN s.signal_id = 'L1_prior_exit_share' THEN 'no source column in COMPANY_DATA'
            WHEN ms.n_matched IS NULL THEN 'no matched vendors'
            WHEN s.signal_id = 'P3_vendor_traffic_growth' AND ms.n_traffic < 5 THEN 'n_basis < min_n'
            WHEN s.signal_id = 'T1_young_headcount_growth' AND ms.n_headcount < 5 THEN 'n_basis < min_n'
            WHEN s.signal_id = 'T2_young_eng_growth' AND ms.n_eng < 5 THEN 'n_basis < min_n'
            WHEN s.signal_id = 'E1_young_vendor_share' AND ms.n_no_founded > 0
                 THEN ms.n_no_founded || ' of ' || ms.n_matched || ' matched vendors lack founded year'
            ELSE ''
        END AS note
    FROM leaves l
    CROSS JOIN (SELECT column1 AS signal_id FROM VALUES
        ('E1_young_vendor_share'), ('G3_b2b_vendor_share'), ('G4_software_vendor_share'),
        ('P3_vendor_traffic_growth'), ('T1_young_headcount_growth'), ('T2_young_eng_growth'),
        ('L1_prior_exit_share')) s
    LEFT JOIN market_stats ms ON ms.market_id = l.market_id
    WHERE l.excluded_reason IS NULL
)
SELECT market_id, signal_id, value, COALESCE(n_basis, 0) AS n_basis, note
FROM long_rows
ORDER BY market_id, signal_id
