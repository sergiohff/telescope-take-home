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
-- @include foundation/leaves.sql
,
-- @include foundation/vendor_company.sql
,
product_leaves AS (
    SELECT cp.{{G2_CATEGORY_PRODUCT.PRODUCT_ID}} AS product_id, cp.{{G2_CATEGORY_PRODUCT.CATEGORY_ID}} AS market_id
    FROM {{G2_CATEGORY_PRODUCT}} cp
    JOIN leaves l ON l.market_id = cp.{{G2_CATEGORY_PRODUCT.CATEGORY_ID}}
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
           cf.{{COMPANY_FUNDING.CB_UUID}}                 AS cb_uuid,
           NULLIF(cf.{{COMPANY_FUNDING.TOTAL_FUNDING_USD}}, 0) AS total_usd,
           (cf.{{COMPANY_FUNDING.EXIT_TYPE}} IN ('acquired', 'ipo')
             AND cf.{{COMPANY_FUNDING.EXITED_AT}} BETWEEN {{WINDOW.EXIT_START}} AND {{WINDOW.EXIT_END}}) AS mart_exit
    FROM parent_vendors pv
    LEFT JOIN {{COMPANY_FUNDING}} cf ON cf.{{COMPANY_FUNDING.URN}} = pv.harmonic_urn
    QUALIFY ROW_NUMBER() OVER (PARTITION BY pv.parent_key, pv.harmonic_urn
                               ORDER BY cf.{{COMPANY_FUNDING.CB_UUID}} NULLS LAST) = 1
),
cb_acquisitions AS (
    SELECT vf.parent_key, vf.harmonic_urn, a.{{CB_ACQUISITIONS.ACQUIRER_UUID}} AS acquirer_uuid,
           a.{{CB_ACQUISITIONS.PRICE_USD}} AS price_usd
    FROM vendor_funding vf
    JOIN {{CB_ACQUISITIONS}} a ON a.{{CB_ACQUISITIONS.ACQUIREE_UUID}} = vf.cb_uuid
    WHERE a.{{CB_ACQUISITIONS.ANNOUNCED_ON}} BETWEEN {{WINDOW.EXIT_START}} AND {{WINDOW.EXIT_END}}
    QUALIFY ROW_NUMBER() OVER (PARTITION BY vf.parent_key, vf.harmonic_urn
                               ORDER BY a.{{CB_ACQUISITIONS.ANNOUNCED_ON}} DESC) = 1
),
cb_ipos AS (
    SELECT DISTINCT vf.parent_key, vf.harmonic_urn
    FROM vendor_funding vf
    JOIN {{CB_IPOS}} i ON i.{{CB_IPOS.ORG_UUID}} = vf.cb_uuid
    WHERE i.{{CB_IPOS.WENT_PUBLIC_ON}} BETWEEN {{WINDOW.EXIT_START}} AND {{WINDOW.EXIT_END}}
),
cb_raised AS (
    SELECT f.{{CB_FUNDING_ROUNDS.ORG_UUID}} AS org_uuid, SUM(f.{{CB_FUNDING_ROUNDS.RAISED_USD}}) AS raised_usd
    FROM {{CB_FUNDING_ROUNDS}} f
    WHERE f.{{CB_FUNDING_ROUNDS.ORG_UUID}} IN (SELECT cb_uuid FROM vendor_funding)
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
           COUNT_IF(price_usd IS NOT NULL AND funding_usd >= {{CONST.EXIT_MULTIPLE_MIN_FUNDING_USD}}) AS n_disclosed,
           MEDIAN(CASE WHEN price_usd IS NOT NULL AND funding_usd >= {{CONST.EXIT_MULTIPLE_MIN_FUNDING_USD}}
                       THEN price_usd / funding_usd END)                  AS median_multiple
    FROM vendor_exit
    GROUP BY parent_key
),
signals AS (
    SELECT parent_key, 'X1_exit_rate' AS signal_id,
           IFF(n_vendors >= {{CONST.MIN_N}}, n_exits / n_vendors, NULL) AS value, n_vendors AS n_basis,
           IFF(n_vendors >= {{CONST.MIN_N}}, 'exits ' || n_exits, 'n_basis ' || n_vendors || ' < min_n') AS note
    FROM parent_stats
    UNION ALL
    SELECT parent_key, 'X2_exit_multiple',
           IFF(n_disclosed >= {{CONST.EXIT_MULTIPLE_MIN_DISCLOSED}}, median_multiple, NULL), n_disclosed,
           IFF(n_disclosed >= {{CONST.EXIT_MULTIPLE_MIN_DISCLOSED}}, '', 'fewer than min disclosed prices')
    FROM parent_stats
    UNION ALL
    SELECT parent_key, 'X3_distinct_acquirers',
           IFF(n_acquisitions >= {{CONST.MIN_N}}, n_acquirers, NULL), n_acquisitions,
           IFF(n_acquisitions >= {{CONST.MIN_N}}, '', 'n_basis ' || n_acquisitions || ' < min_n')
    FROM parent_stats
)
SELECT mp.market_id, s.signal_id, s.value, s.n_basis, s.note
FROM market_parent mp
JOIN signals s ON s.parent_key = mp.parent_key
ORDER BY mp.market_id, s.signal_id
