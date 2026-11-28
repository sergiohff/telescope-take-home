-- Signals:   none (face-validity review)
-- Question:  How many attributed reviews per top-20 market are seller-invited (excluded by the pipeline), last24?
-- Method:    Copy of foundation market_reviews attribution (1/k weights, last24) WITHOUT the seller filter;
--            seller-invited = same rule as the pipeline. One aggregated row per market.
-- Assumes:   Top-20 market ids from output/scored_markets.csv (rank 1-20, run of 14:53).
-- Rejected:  Including the include file: it already drops seller reviews, so the excluded count is unreachable that way.
WITH
-- @include foundation/leaves.sql
,
product_leaves AS (
    SELECT cp.{{G2_CATEGORY_PRODUCT.PRODUCT_ID}} AS product_id, cp.{{G2_CATEGORY_PRODUCT.CATEGORY_ID}} AS market_id,
           COUNT(*) OVER (PARTITION BY cp.{{G2_CATEGORY_PRODUCT.PRODUCT_ID}}) AS leaf_count
    FROM {{G2_CATEGORY_PRODUCT}} cp
    JOIN leaves l ON l.market_id = cp.{{G2_CATEGORY_PRODUCT.CATEGORY_ID}}
)
SELECT pl.market_id,
       SUM(1.0 / pl.leaf_count) AS all_reviews_last24,
       SUM(IFF(COALESCE(LOWER(r.{{G2_REVIEW.SOURCE}}), '') LIKE 'invitation from a seller%'
            OR COALESCE(LOWER(r.{{G2_REVIEW.SOURCE}}), '') LIKE '%on behalf of seller%', 1.0 / pl.leaf_count, 0)) AS seller_reviews_last24
FROM {{G2_REVIEW}} r
JOIN product_leaves pl ON pl.product_id = r.{{G2_REVIEW.PRODUCT_ID}}
WHERE pl.market_id IN (1009692,1009064,1010585,1012436,1080,1652,1012865,257,1005889,90,1082,411,1580,2873,1010786,1011644,1013461,2387,1014089,1797)
  AND r.{{G2_REVIEW.SUBMITTED_DATE}}::date BETWEEN {{WINDOW.PRIOR_START}} AND {{WINDOW.RECENT_END}}
GROUP BY pl.market_id
ORDER BY pl.market_id
