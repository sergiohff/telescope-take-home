-- Signals:   W_top3_share, W_hhi
-- Question:  How concentrated is a market's review volume among its vendors?
-- Method:    Weighted (1/k) non-seller reviews in last24 summed per vendor (PRODUCT.VENDOR_ID). top3 = share of the 3 largest
--            vendors; HHI = sum of squared vendor shares (0-1). n_basis: reviews for top3, vendors for HHI.
-- Assumes:   A vendor with several products in one market is one competitor; vendor_id is populated on 100% of products.
-- Rejected:  Product-level shares: a vendor's second SKU would look like a separate challenger and understate concentration.
WITH
-- @include foundation/leaves.sql
,
-- @include foundation/market_reviews.sql
,
vendor_share AS (
    SELECT
        mr.market_id,
        p.{{G2_PRODUCT.VENDOR_ID}}                                              AS vendor_id,
        SUM(mr.weight)                                                          AS vendor_reviews
    FROM market_reviews mr
    JOIN {{G2_PRODUCT}} p ON p.{{G2_PRODUCT.ID}} = mr.product_id
    WHERE mr.window_name IS NOT NULL
    GROUP BY mr.market_id, p.{{G2_PRODUCT.VENDOR_ID}}
),
ranked AS (
    SELECT market_id, vendor_reviews,
           ROW_NUMBER() OVER (PARTITION BY market_id ORDER BY vendor_reviews DESC) AS vendor_rank,
           SUM(vendor_reviews) OVER (PARTITION BY market_id)                       AS total_reviews
    FROM vendor_share
),
concentration AS (
    SELECT
        market_id,
        MAX(total_reviews)                                                      AS total_reviews,
        COUNT(*)                                                                AS n_vendors,
        SUM(CASE WHEN vendor_rank <= 3 THEN vendor_reviews ELSE 0 END) / MAX(total_reviews) AS top3_share,
        SUM(POWER(vendor_reviews / total_reviews, 2))                           AS hhi
    FROM ranked
    GROUP BY market_id
)
SELECT market_id, 'W_top3_share' AS signal_id, top3_share AS value, ROUND(total_reviews)::int AS n_basis,
       CASE WHEN n_vendors <= 3 THEN 'market has 3 or fewer vendors' END AS note
FROM concentration
UNION ALL
SELECT market_id, 'W_hhi', hhi, n_vendors, NULL
FROM concentration
