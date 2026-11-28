-- Signals:   X1_exit_rate, X2_exit_multiple, X3_distinct_acquirers
-- Question:  Do vendors in this market's parent category actually get bought or go public, and at what multiple?
-- Method:    Parent level (parent_id; a root leaf is its own parent). Parent vendors = distinct matched Harmonic
--            companies across all leaves of the parent. Exited = COMPANY_FUNDING exit_type acquired/ipo with
--            exited_at in exit_window, OR a Crunchbase acquisition/IPO of the same cb_uuid in the window.
--            X2 = median price/funding over exited acquirees with >= MIN_FUNDING raised and a disclosed price.
-- Assumes:   Vendor domain -> Harmonic rank-1 domain match is right; cb_uuid in COMPANY_FUNDING identifies the
--            Crunchbase org; an acquired vendor whose domain redirects to the acquirer is invisible (undercount).
-- Rejected:  Counting only COMPANY_FUNDING exits: Crunchbase acquisitions add exits the mart misses (see notes).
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
product_leaves AS (
    SELECT cp.PRODUCT_ID AS product_id, cp.CATEGORY_ID AS market_id
    FROM ARCHIVE_G2.STANDARD.CATEGORY_PRODUCT cp
    JOIN leaves l ON l.market_id = cp.CATEGORY_ID
),
market_parent AS (
    SELECT market_id, COALESCE(NULLIF(parent_id, 0), market_id) AS parent_key
    FROM leaves
    WHERE excluded_reason IS NULL
),
parent_vendors AS (
    SELECT DISTINCT mp.parent_key, vc.harmonic_urn
    FROM product_leaves pl
    JOIN market_parent mp ON mp.market_id = pl.market_id
    JOIN vendor_company vc ON vc.product_id = pl.product_id
    WHERE vc.harmonic_urn IS NOT NULL
),
vendor_funding AS (
    SELECT pv.parent_key, pv.harmonic_urn,
           cf.CB_UUID                 AS cb_uuid,
           NULLIF(cf.TOTAL_RAISED_USD, 0) AS total_usd,
           (cf.EXIT_TYPE IN ('acquired', 'ipo')
             AND cf.EXITED_AT BETWEEN '2016-10-01'::date AND '2026-09-30'::date) AS mart_exit
    FROM parent_vendors pv
    LEFT JOIN TELESCOPE_PROD.MARTS.COMPANY_FUNDING cf ON cf.HARMONIC_URN = pv.harmonic_urn
    QUALIFY ROW_NUMBER() OVER (PARTITION BY pv.parent_key, pv.harmonic_urn
                               ORDER BY cf.CB_UUID NULLS LAST) = 1
),
cb_acquisitions AS (
    SELECT vf.parent_key, vf.harmonic_urn, a."acquirer_identifier":uuid::string AS acquirer_uuid,
           a."price":value_usd::number AS price_usd
    FROM vendor_funding vf
    JOIN CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.ACQUISITIONS a ON a."acquiree_identifier":uuid::string = vf.cb_uuid
    WHERE a."announced_on":value::date BETWEEN '2016-10-01'::date AND '2026-09-30'::date
    QUALIFY ROW_NUMBER() OVER (PARTITION BY vf.parent_key, vf.harmonic_urn
                               ORDER BY a."announced_on":value::date DESC) = 1
),
cb_ipos AS (
    SELECT DISTINCT vf.parent_key, vf.harmonic_urn
    FROM vendor_funding vf
    JOIN CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.IPOS i ON i."organization_identifier":uuid::string = vf.cb_uuid
    WHERE i."went_public_on"::date BETWEEN '2016-10-01'::date AND '2026-09-30'::date
),
cb_raised AS (
    SELECT f."funded_organization_identifier":uuid::string AS org_uuid, SUM(f."money_raised":value_usd::number) AS raised_usd
    FROM CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC.FUNDING_ROUNDS f
    WHERE f."funded_organization_identifier":uuid::string IN (SELECT cb_uuid FROM vendor_funding)
    GROUP BY 1
),
vendor_exit AS (
    SELECT vf.parent_key, vf.harmonic_urn,
           (COALESCE(vf.mart_exit, FALSE) OR ca.harmonic_urn IS NOT NULL OR ci.harmonic_urn IS NOT NULL) AS exited,
           ca.harmonic_urn IS NOT NULL AS has_cb_acquisition,
           ca.acquirer_uuid, ca.price_usd,
           COALESCE(vf.total_usd, cr.raised_usd) AS funding_usd
    FROM vendor_funding vf
    LEFT JOIN cb_acquisitions ca ON ca.parent_key = vf.parent_key AND ca.harmonic_urn = vf.harmonic_urn
    LEFT JOIN cb_ipos ci ON ci.parent_key = vf.parent_key AND ci.harmonic_urn = vf.harmonic_urn
    LEFT JOIN cb_raised cr ON cr.org_uuid = vf.cb_uuid
),
parent_stats AS (
    SELECT parent_key,
           COUNT(*)                                                       AS n_vendors,
           COUNT_IF(exited)                                               AS n_exits,
           COUNT_IF(has_cb_acquisition)                                   AS n_acquisitions,
           COUNT(DISTINCT acquirer_uuid)                                  AS n_acquirers,
           COUNT_IF(price_usd IS NOT NULL AND funding_usd >= 5000000) AS n_disclosed,
           MEDIAN(CASE WHEN price_usd IS NOT NULL AND funding_usd >= 5000000
                       THEN price_usd / funding_usd END)                  AS median_multiple
    FROM vendor_exit
    GROUP BY parent_key
),
signals AS (
    SELECT parent_key, 'X1_exit_rate' AS signal_id,
           IFF(n_vendors >= 5, n_exits / n_vendors, NULL) AS value, n_vendors AS n_basis,
           IFF(n_vendors >= 5, 'exits ' || n_exits, 'n_basis ' || n_vendors || ' < min_n') AS note
    FROM parent_stats
    UNION ALL
    SELECT parent_key, 'X2_exit_multiple',
           IFF(n_disclosed >= 3, median_multiple, NULL), n_disclosed,
           IFF(n_disclosed >= 3, '', 'fewer than min disclosed prices')
    FROM parent_stats
    UNION ALL
    SELECT parent_key, 'X3_distinct_acquirers',
           IFF(n_acquisitions >= 5, n_acquirers, NULL), n_acquisitions,
           IFF(n_acquisitions >= 5, '', 'n_basis ' || n_acquisitions || ' < min_n')
    FROM parent_stats
)
SELECT mp.market_id, s.signal_id, s.value, s.n_basis, s.note
FROM market_parent mp
JOIN signals s ON s.parent_key = mp.parent_key
ORDER BY mp.market_id, s.signal_id
