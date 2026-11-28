-- Signals:   none (model check A: backtest with a proxy label; not scored)
-- Question:  Did markets with early-stage venture activity or exits before Oct 2024 see more early rounds after?
-- Method:    Vendors of products reviewed in W1 (2023-10..2024-09) per leaf, bridged to Crunchbase via cb_uuid.
--            Label = pre_seed/seed/angel/series_a rounds announced 2024-10-01..2026-09-30; feature = same count
--            2022-10-01..2024-09-30. Parent exits = vendors of all leaves of the parent exited before 2024-10-01.
-- Assumes:   Vendor set is fixed at W1 activity (no look-ahead); rounds are credited to every market of a vendor (no 1/k).
-- Rejected:  Vendors active in W2 (starts 2024-10): that would take the feature window past the label start.
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
-- @include foundation/vendor_company.sql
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
    SELECT cf.{{COMPANY_FUNDING.URN}} AS harmonic_urn, cf.{{COMPANY_FUNDING.CB_UUID}} AS cb_uuid
    FROM {{COMPANY_FUNDING}} cf
    WHERE cf.{{COMPANY_FUNDING.URN}} IN (SELECT harmonic_urn FROM market_vendors)
      AND cf.{{COMPANY_FUNDING.CB_UUID}} <> ''
),
rounds AS (
    SELECT r.{{CB_FUNDING_ROUNDS.ORG_UUID}} AS org_uuid,
           r.{{CB_FUNDING_ROUNDS.ORG_UUID}} || r.{{CB_FUNDING_ROUNDS.INVESTMENT_TYPE}}
               || r.{{CB_FUNDING_ROUNDS.ANNOUNCED_ON}}::string AS round_key,
           r.{{CB_FUNDING_ROUNDS.ANNOUNCED_ON}} >= '2024-10-01'::date AS is_label
    FROM {{CB_FUNDING_ROUNDS}} r
    WHERE r.{{CB_FUNDING_ROUNDS.INVESTMENT_TYPE}} IN ('pre_seed', 'seed', 'angel', 'series_a')
      AND r.{{CB_FUNDING_ROUNDS.ANNOUNCED_ON}} BETWEEN '2022-10-01'::date AND '2026-09-30'::date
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
                      AND cf.{{COMPANY_FUNDING.EXITED_AT}} < '2024-10-01'::date) AS mart_exit
    FROM parent_vendors pv
    LEFT JOIN {{COMPANY_FUNDING}} cf ON cf.{{COMPANY_FUNDING.URN}} = pv.harmonic_urn
    GROUP BY pv.parent_key, pv.harmonic_urn
),
parent_exits AS (
    SELECT ve.parent_key, COUNT(*) AS parent_vendors,
           COUNT_IF(COALESCE(ve.mart_exit, FALSE) OR a.acquiree_uuid IS NOT NULL) AS parent_exits
    FROM vendor_exit ve
    LEFT JOIN (SELECT DISTINCT {{CB_ACQUISITIONS.ACQUIREE_UUID}} AS acquiree_uuid FROM {{CB_ACQUISITIONS}}
               WHERE {{CB_ACQUISITIONS.ANNOUNCED_ON}} < '2024-10-01'::date) a
        ON a.acquiree_uuid = ve.cb_uuid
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
