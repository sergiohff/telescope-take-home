-- Signals:   W_leader_net_switch_out, A_greenfield_switch_share
-- Question:  Are incumbents bleeding buyers to other products, and are switchers coming from spreadsheets rather than products?
-- Method:    Last24, non-seller reviews, 1/k weights. Incumbents = top 3 vendors by last24 reviews. Switch-out = reviews anywhere
--            whose SWITCH_FROM_PRODUCT_ID is an incumbent product (credited to that product's market, 1/k). Switch-in = incumbent
--            reviews with switched = 'Yes'. Net = (out - in) / incumbent reviews; null if incumbent reviews < CONST.MIN_N.
--            Greenfield share = switch reviews (switched = 'Yes', previous solution non-empty) naming a greenfield term.
-- Assumes:   SWITCH_FROM_PRODUCT_ID (351,684 rows) is a reliable id; switches between two products of one vendor are not removed.
-- Rejected:  Matching PREVIOUS_SOLUTION names to PRODUCT.NAME: ambiguous (duplicate names), the id column covers it exactly.
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
vendor_reviews AS (
    SELECT mr.*, p.{{G2_PRODUCT.VENDOR_ID}} AS vendor_id
    FROM market_reviews mr
    JOIN {{G2_PRODUCT}} p ON p.{{G2_PRODUCT.ID}} = mr.product_id
    WHERE mr.window_name IS NOT NULL
),
vendor_rank AS (
    SELECT market_id, vendor_id,
           ROW_NUMBER() OVER (PARTITION BY market_id ORDER BY SUM(weight) DESC) AS vendor_rank
    FROM vendor_reviews
    GROUP BY market_id, vendor_id
),
incumbent_totals AS (
    SELECT vr.market_id,
           SUM(vr.weight)                                                   AS incumbent_reviews,
           SUM(CASE WHEN vr.switched = 'Yes' THEN vr.weight ELSE 0 END)     AS switch_ins
    FROM vendor_reviews vr
    JOIN vendor_rank r ON r.market_id = vr.market_id AND r.vendor_id = vr.vendor_id AND r.vendor_rank <= 3
    GROUP BY vr.market_id
),
incumbent_products AS (
    SELECT pl.product_id, pl.market_id, 1.0 / pl.leaf_count AS weight
    FROM product_leaves pl
    JOIN {{G2_PRODUCT}} p ON p.{{G2_PRODUCT.ID}} = pl.product_id
    JOIN vendor_rank r ON r.market_id = pl.market_id AND r.vendor_id = p.{{G2_PRODUCT.VENDOR_ID}} AND r.vendor_rank <= 3
),
switch_outs AS (
    SELECT ip.market_id, SUM(ip.weight) AS switch_outs
    FROM {{G2_REVIEW}} r
    JOIN incumbent_products ip ON ip.product_id = TRY_TO_NUMBER(r.{{G2_REVIEW.SWITCH_FROM_PRODUCT_ID}})
    WHERE r.{{G2_REVIEW.SUBMITTED_DATE}}::date BETWEEN {{WINDOW.LAST24_START}} AND {{WINDOW.LAST24_END}}
      -- Same vendor-solicited rule as foundation/market_reviews.sql.
      AND NOT (COALESCE(LOWER(r.{{G2_REVIEW.SOURCE}}), '') LIKE 'invitation from a seller%'
            OR COALESCE(LOWER(r.{{G2_REVIEW.SOURCE}}), '') LIKE '%on behalf of seller%')
    GROUP BY ip.market_id
),
greenfield AS (
    SELECT
        market_id,
        SUM(weight)                                                         AS switch_reviews,
        SUM(CASE WHEN RLIKE(prev, '.*\\b(spreadsheets?|excel|google sheets|in-house|in house|inhouse|homegrown|home grown|manual|paper|none|nothing|email)\\b.*') THEN weight ELSE 0 END)      AS greenfield_reviews
    FROM (
        SELECT market_id, weight, LOWER(REGEXP_REPLACE(previous_solution, '[^a-zA-Z0-9 -]', '')) AS prev
        FROM market_reviews
        WHERE window_name IS NOT NULL AND switched = 'Yes' AND NULLIF(previous_solution, '') IS NOT NULL
    )
    GROUP BY market_id
)
SELECT t.market_id, 'W_leader_net_switch_out' AS signal_id,
       CASE WHEN t.incumbent_reviews >= {{CONST.MIN_N}}
            THEN (COALESCE(o.switch_outs, 0) - t.switch_ins) / t.incumbent_reviews END AS value,
       ROUND(t.incumbent_reviews)::int AS n_basis,
       CASE WHEN t.incumbent_reviews < {{CONST.MIN_N}} THEN 'incumbent reviews < min_n' END AS note
FROM incumbent_totals t
LEFT JOIN switch_outs o ON o.market_id = t.market_id
UNION ALL
SELECT market_id, 'A_greenfield_switch_share',
       CASE WHEN switch_reviews >= {{CONST.MIN_N}} THEN greenfield_reviews / switch_reviews END,
       ROUND(switch_reviews)::int,
       CASE WHEN switch_reviews < {{CONST.MIN_N}} THEN 'switch reviews < min_n' END
FROM greenfield
