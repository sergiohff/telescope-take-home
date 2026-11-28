-- Signals:   none (model features "as of today", the input to the learned ranking)
-- Question:  The same features the backtest learned its weights on, measured now instead of in Sep 2024.
-- Method:    sql/review/backtest_labels.sql shifted two years: vendors of products reviewed Oct 2025-Sep 2026,
--            early-stage rounds Oct 2024-Sep 2026 (rounds_feature), parent exits before Oct 2026.
--            rounds_label is always 0 here (no future window); it is kept so both files share one shape.
-- Assumes:   The relation learned on 2024 features still holds two years later.
-- Rejected:  Re-using the 2024 features to rank today: that would rank markets on two-year-old evidence.
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
-- @include foundation/vendor_company.sql
,
active_now AS (
    SELECT DISTINCT market_id, product_id
    FROM market_reviews
    WHERE review_date BETWEEN '2025-10-01'::date AND '2026-09-30'::date
),
market_vendors AS (
    SELECT DISTINCT a.market_id, vc.harmonic_urn
    FROM active_now a
    JOIN vendor_company vc ON vc.product_id = a.product_id
    WHERE vc.harmonic_urn IS NOT NULL
),
vendor_cb AS (
    SELECT cf.{{COMPANY_FUNDING.URN}} AS harmonic_urn, cf.{{COMPANY_FUNDING.CB_UUID}} AS cb_uuid
    FROM {{COMPANY_FUNDING}} cf
    WHERE cf.{{COMPANY_FUNDING.URN}} IN (SELECT harmonic_urn FROM market_vendors)
      AND cf.{{COMPANY_FUNDING.CB_UUID}} <> ''
),
rounds AS (
    SELECT r.{{CB_FUNDING_ROUNDS.ORG_UUID}} AS org_uuid,
           r.{{CB_FUNDING_ROUNDS.ORG_UUID}} || r.{{CB_FUNDING_ROUNDS.INVESTMENT_TYPE}}
               || r.{{CB_FUNDING_ROUNDS.ANNOUNCED_ON}}::string AS round_key,
           r.{{CB_FUNDING_ROUNDS.ANNOUNCED_ON}} >= '2026-10-01'::date AS is_label
    FROM {{CB_FUNDING_ROUNDS}} r
    WHERE r.{{CB_FUNDING_ROUNDS.INVESTMENT_TYPE}} IN ('pre_seed', 'seed', 'angel', 'series_a')
      AND r.{{CB_FUNDING_ROUNDS.ANNOUNCED_ON}} BETWEEN '2024-10-01'::date AND '2026-09-30'::date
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
    SELECT cp.{{G2_CATEGORY_PRODUCT.PRODUCT_ID}} AS product_id, mp.parent_key
    FROM {{G2_CATEGORY_PRODUCT}} cp
    JOIN market_parent mp ON mp.market_id = cp.{{G2_CATEGORY_PRODUCT.CATEGORY_ID}}
),
parent_vendors AS (
    SELECT DISTINCT pl.parent_key, vc.harmonic_urn
    FROM parent_products pl
    JOIN vendor_company vc ON vc.product_id = pl.product_id
    WHERE vc.harmonic_urn IS NOT NULL
),
vendor_exit AS (
    SELECT pv.parent_key, pv.harmonic_urn,
           MAX(cf.{{COMPANY_FUNDING.CB_UUID}}) AS cb_uuid,
           BOOLOR_AGG(cf.{{COMPANY_FUNDING.EXIT_TYPE}} IN ('acquired', 'ipo')
                      AND cf.{{COMPANY_FUNDING.EXITED_AT}} < '2026-10-01'::date) AS mart_exit
    FROM parent_vendors pv
    LEFT JOIN {{COMPANY_FUNDING}} cf ON cf.{{COMPANY_FUNDING.URN}} = pv.harmonic_urn
    GROUP BY pv.parent_key, pv.harmonic_urn
),
parent_exits AS (
    SELECT ve.parent_key, COUNT(*) AS parent_vendors,
           COUNT_IF(COALESCE(ve.mart_exit, FALSE) OR a.acquiree_uuid IS NOT NULL) AS parent_exits
    FROM vendor_exit ve
    LEFT JOIN (SELECT DISTINCT {{CB_ACQUISITIONS.ACQUIREE_UUID}} AS acquiree_uuid FROM {{CB_ACQUISITIONS}}
               WHERE {{CB_ACQUISITIONS.ANNOUNCED_ON}} < '2026-10-01'::date) a
        ON a.acquiree_uuid = ve.cb_uuid
    GROUP BY ve.parent_key
)
SELECT l.market_id, mp.parent_key,
       (SELECT COUNT(*) FROM active_now a WHERE a.market_id = l.market_id) AS products_now,
       (SELECT COUNT(*) FROM market_vendors v WHERE v.market_id = l.market_id) AS vendors_now,
       COALESCE(r.rounds_label, 0) AS rounds_label,
       COALESCE(r.rounds_feature, 0) AS rounds_feature,
       COALESCE(pe.parent_exits, 0) AS parent_exits,
       COALESCE(pe.parent_vendors, 0) AS parent_vendors
FROM leaves l
JOIN market_parent mp ON mp.market_id = l.market_id
LEFT JOIN market_rounds r ON r.market_id = l.market_id
LEFT JOIN parent_exits pe ON pe.parent_key = mp.parent_key
ORDER BY l.market_id
